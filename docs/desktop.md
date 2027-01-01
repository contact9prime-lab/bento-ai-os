# The Desktop

Bento is a full desktop environment, not a chat box. This guide covers the shell — windows, the
taskbar, virtual desktops, widgets, themes, shortcuts — and the catalog of built-in apps.

---

## The shell

### Windows

![Four Bento windows stacked on the desktop: the focused one carries an accent ring and the full shadow, the rest recede](screenshots/windows.png)

Every app opens in a draggable, resizable window with minimize / maximize / close and proper
z-ordering. Double-click a title bar to maximize. The **taskbar** at the bottom tracks open windows.

### Windows sleep when you stop looking at them
On a native desktop every app is its own process, and a window you cannot see costs you nothing.
Bento apps are all live DOM in a single browser tab, so nothing about being minimized used to
stop an app's poller from firing — ten open apps meant ten pollers, ten requests and ten
re-renders competing for one main thread. That is the "it gets slow once several apps are loaded"
a native desktop doesn't have.

So windows have a lifecycle. A window is **awake** when you can actually see it, and **asleep**
when it is minimized, on another desktop, buried under a maximized window, or the page itself is
in the background. Asleep windows keep their state and their DOM — reopening is instant — but
stop doing periodic work. Waking runs that work immediately, so a window never comes back showing
a stale frame.

Measured on a desktop with six apps open, every one of them minimized:

| | requests in 10s |
|---|---|
| before | 25, including five full-screen captures from Host Screen |
| after | 2 |

Task Manager marks sleeping windows, so a background app whose numbers have stopped is
explained rather than mysterious.

### The app deck & system apps
Apps live in groups on **All apps**. Open it from the launcher button in the dock, or rest the pointer in the
bottom left corner. With the immersive look switched off, the same groups sit on the desktop above the prompt
bar. Alongside your groups, a **System
apps** group lists the applications installed on the machine itself, with their real icons — in
every run mode, whether Bento *is* your session or a window inside someone else's. Click one to
launch it on the host; right-click for *Show all applications*, or to hide the group.

### Arranging it: drag a tile, drag a group, hide what you never open
The deck is yours to arrange, and it is arranged by dragging rather than by a menu.

- **Drag a tile** to reorder it inside its group, or onto another group to move it there. The
  tiles around it part as you go, so what is on screen is the arrangement you are about to get.
  Drop it on a **folded** group and that group takes the app and opens.
- **Drag a group by its name** to reorder the groups themselves.
- **On a phone**, press and hold a tile for a moment first. A finger that moves straight away is
  scrolling the deck, which is what you want nine times out of ten.
- **Right-click a tile** for the same moves without a pointer: *Move earlier*, *Move later*,
  *Move to <group>*, *Pin to dock*.

**Hiding** is on the same menu: *Hide from the desktop*. The tile leaves the shelf and the app
stays installed — it is still in the launcher, still in the prompt bar, and still on the app wall,
where it shows dimmed and marked `hidden` so you can put it back with
*Show on the desktop*. A group whose apps you have hidden says how many, and its right-click menu
offers them all back at once. Nothing here deletes anything.

Your arrangement, your folded groups and your hidden list live in this browser's local storage, so
they are per-machine and instant. `bento apps` in a terminal always lists every app, hidden or not.

### Start menu & dock
- **Start** (bottom-left) opens the full app menu with descriptions.
- The **dock** next to Start holds quick-launch shortcuts for your favorite apps, each showing a dot
  when running. Right-click a dock icon to remove it.

![Removing the Office from the dock: the toast says the Launcher still has it and how to pin it
back, with an Undo button](screenshots/dock-removed-undo.png)

Removing an icon only takes it off the dock. The app is still in the Launcher, the prompt bar
and the deck. The toast says so and offers **Undo**. To put it back later, right-click the app in
the Launcher → **Pin to dock**.

A new desktop's dock holds six apps: Chat, Goals, Projects, Missions, App Studio and Files. A dock you
arranged yourself is left alone.

### Home

![Home under the ask bar: two things waiting, the app being made with its parts, and what's next](screenshots/home-desk.png)

With no window open, Home sits under the ask bar. It shows only what is true now, in this order:

- **Waiting for you**: a step that needs your yes, and what the Brief holds for you. You can answer here.
- **Today's step** of a goal.
- **Working on it now**: what is being made, how many of its parts are done and the one in hand. Tap
  it to watch, look at it so far, or stop it.
- **Just finished**: open it, or put the line away.
- **What's next**: one thing, why it matters, and the plan for it. Your steps are marked "you".
  **Start** sends it as your message in that thing's own chat, so every step still asks as usual.
  **Not now** brings it back in three days. **Never** doesn't.

When something is finished your AI works out what would matter next, at most six times a day and with
none of its tools. Settings → Agents → **Plans ahead** turns that off. What plain rules find, such as a
goal with no plan or a built site that isn't online, still shows.

![Home on a phone, the same things in the same order](screenshots/home-phone.png)

In a terminal: `bento home`, and `bento next`.

### Messages that pop up

Everything that pops up is in one column at the bottom right, on a phone above the tabs. Nothing lands on
top of anything else. At most three show at once, the same message counts up instead of repeating, and
each stays as long as it takes to read. A question stays until it's answered; if you leave it, it
tucks into a small line you can open again.

![A question, an update and a message in one column, none over another](screenshots/popups-desk.png)

### Questions from the prompt bar

![Chat's sidebar with a "From the prompt bar" group: each question asked from the bar is its own
thread, titled with the question](screenshots/chat-bar-threads.png)

Every new question you ask the prompt bar starts its own conversation in Chat, titled with what
you asked, under **From the prompt bar**. A follow-up asked while the answer's card is still open
continues that thread. **Open in Chat** on a card opens that card's thread. The thread exists as
soon as you press Enter, so a question queued behind another turn is already in the list.

Before, every question from the bar went into one thread called "Desktop", so the list showed
"Desktop" and nothing else.

### Desktop icons
There are none, deliberately: the desktop is wallpaper and the apps live on All apps,
where they are grouped, searchable and arrangeable. See **Arranging it** above.

### Virtual desktops
A pager in the taskbar (`1 2 +`) gives you multiple desktops:
- **Click** a number to switch; **right-click** a number to move the active window there.
- **Control+1** to **Control+9** goes to a desktop (⌃ on a Mac).
- Widgets are **per-desktop**, so each desktop is its own workspace.

#### What a desktop shows

Each desktop has a scene of its own, and you choose it on the desktop. The button beside the
pager names the scene of the desktop in front ("Town", "Devices", "App Hub"); press it for the
menu. Adding a desktop with **+** takes you there and opens the menu. On a phone the button sits
under the menu bar, where it is big enough to tap.

![The desktop's menu: its scene and the company it opens](screenshots/desk-menu.png)

![The same menu on a phone, under the button below the menu bar](screenshots/desk-menu-phone.png)

The three at the top are the ones most people switch between:

- **Town** is your agents and departments as a place.
- **Devices** is every machine and its alarms, live.
- **App Hub** is your widgets as a board, your apps under them, and the chat docked on the right.
  Fold the chat with the arrow on the bar and the board takes the whole width. Widgets run only
  while the desktop is bare, so a window over the hub costs nothing.

![The App Hub: widgets as a board, apps under them, the chat on the right](screenshots/app-hub.png)

On a phone the board is one column and the prompt bar stays at the bottom.

![The App Hub on a phone: the widget board in one column](screenshots/app-hub-phone.png)

The other scenes are under **More scenes**. A small machine's own screen is offered only the
scenes it can draw; the App Hub is not one of them yet, because what its widgets cost there has
not been measured.

Right-click the desktop for the same three. The menu's **Scene on this desktop** row changes the
desktop you clicked, and **More scenes…** opens the full menu.

![Right-clicking the desktop: the Scene on this desktop row with Town, Devices and App Hub](screenshots/ctx-scene-desk.png)

#### A company per desktop

If you keep two or more companies, the menu has a **Company** row. Pick one and coming to that
desktop opens that company. Leave it on **Whichever is open** and the desktop keeps the company
you were in. The open company belongs to your account, so another browser signed in as you
moves with it.

A Devices desktop that opens a company shows that company's machines. See
[Which company a machine is for](network.md#which-company-a-machine-is-for).

Once you have two companies, each keeps its own scenes and theme, and the desktop changes with the company. Tick
**Keep this scene for** the company in this menu to use one scene on all its desktops. See
[A scene and a theme of its own](company.md#a-scene-and-a-theme-of-its-own).

Removing a desktop moves the ones after it down by one, with their windows, scene and company.

A terminal has no desktops or scenes. `bento company open NAME` switches companies there.

### Command palette
Press **Alt+Space** or **Ctrl+Space** anywhere for a fast launcher: fuzzy-search to open any app, run
an action (new chat, clear session, toggle voice, reset wallpaper), or choose **"Ask …"** to send
your text straight to the agent.

It also finds the places inside apps by the words people use for them. Type **channel**,
**telegram** or **whatsapp** and you get Settings → Channels. **flow**, **workflow** or
**trigger** gives Missions, **job** gives Missions, **api key** gives AI
providers, **mail** gives Accounts. They are listed under "In apps", and Enter opens the pane
itself, not just the app. The app wall's search finds them too, but only while you are
searching, so the wall itself stays a wall of apps.

![The prompt bar with "channel" typed: Channels under "In apps", Settings → Channels](screenshots/prompt-bar-places.png)

Every setting is in it, not only a list of favourites: Bento reads its own Settings and indexes each
card and switch by its name and the words it is searched by. The tabs of System Settings and
Oversight are in it too, so **remote** gives Remote access and **jail** gives the folder jail and
Oversight → Exposure. Opening a setting this way scrolls to it and lights it for a moment.

Chat finds them too. While you type in Chat, or in an app's agent panel, a list opens above the box
when your words name a place. The first row is what you typed, and Enter sends it to the agent as
always. Under it are up to five places. Press ↓ and Enter, or Tab, or tap one to open it; nothing is
sent. Words like "open", "show me" and "where is" are read past, so **open the remote access
settings** finds Remote access.

![Chat with "open the remote access settings" typed: your line first, Remote access under it](screenshots/places-chat.png)

![The same list on a phone: your line first, Remote access under it](screenshots/places-chat-phone.png)

You can also ask the agent: "open the folder jail" opens that card in Settings on your screen. It
opens what you may use and changes nothing, and tells you when something is only for an admin. It
works with every brain, Claude Code and the other agent CLIs included, and needs a screen of yours
to be open.

![The agent opened Settings at the folder jail after "open the folder jail"](screenshots/places-agent.png)

What only an admin can change, like remote access, the folder jail, backups and the machine's
network, isn't offered to somebody who isn't an admin on a machine with accounts. The machine still
refuses the change itself; this keeps the list to what you can use.

![The prompt bar with "jail" typed: Exposure, the machine's own limit and the folder jail](screenshots/places-jail.png)

### Fullscreen
Press **F11** (or use the Settings button) to toggle fullscreen. Launched via `bento app`, the
desktop opens fullscreen automatically, hiding the host taskbar.

### The menu bar on a smaller screen
Nothing in the menu bar wraps or slides under its neighbour. When the screen is too narrow
for all of it, the bar carries on down the right edge of the screen: the mic, network, sound
and battery and notifications move into a thin rail there, and the top bar keeps the menus,
your space, your name and the brain. Once a screen has needed the rail it stays, and windows make room for it. If
that still isn't enough, the date goes, then your chip and the brain chip move to the rail too.

Only past that does it hide things, least useful first: the words "Bento Box AI", the ADMIN
tag (shown only when somebody else has an account here) and the model name, then the space name gets shorter, then your name (your initial stays),
then the app's name. Last of all, File, Edit, View, Window and Help fold into one ☰ menu with
the same items. Everything hidden is still a tooltip or a click away.

When Bento is the whole desktop (the session), the bar hides things instead of using the
rail, because native windows would cover it. A phone keeps its own layout.

![At 1366 wide the top bar keeps everything and the icons sit in a rail down the right edge](screenshots/menubar-rail-1366.png)

### The network
Where the machine runs NetworkManager, the menu bar shows its network beside the sound and
battery: Wi-Fi with its signal, wired, or **Offline** in amber. Click it to see the networks in
range and join one. Joining is for an admin. Offline also says what it costs (a cloud brain
can't answer until the machine is back), and when the network returns you get one toast naming
it. It's the network of the machine Bento runs on: from a phone or another computer the panel
says so, and asks before switching, because that device may lose the page if the new network is
a different one. Without NetworkManager (a Mac, a container) the button isn't shown. In a
terminal it's `bento wifi`.

![The menu bar at 1366 wide with the network panel open, listing Wi-Fi networks in range](screenshots/menubar-network-1366.png)

![The network button reading Offline in amber, its panel saying cloud brains can't answer until it's back](screenshots/menubar-offline-1440.png)

### Power & session
The **⏻ button** at the right of the menu bar carries real session controls — lock screen,
restart Bento, suspend, log out, restart and power off the machine (via
`loginctl`/`systemctl` on Linux, `pmset`/System Events on macOS; each destructive action asks
you to confirm). Apps can never reach these controls; the agent's shell keeps hard-blocking
`shutdown`/`reboot` commands.

Booting straight into Bento is no longer just a direction — Bento installs as a real
**Wayland login session** (and optionally boots the machine directly into it). See
**[Bento as your desktop environment](desktop-environment.md)** for the session, the
System Settings app (wifi, bluetooth, displays, sound, power), notifications, and the
lock screen.

---

## Widgets

Pin any app to the desktop as a **live tile**:
- From **App Studio**, select an app and choose **Pin to desktop**, or ask the agent
  (*"pin the stock tracker to my desktop"*).
- Widgets are frameless; hover to reveal a small toolbar (refresh, open in a window, unpin).
- **Drag** to move (snaps to a grid), drag the corner to resize — positions persist and restore on
  startup.
- Start menu → **▦ Arrange widgets** tiles them neatly.

Because widgets are full apps, they can poll on a schedule, call the OS, run tools, and update in
real time.

### What an app opens with

Each app starts with the one thing to know, in large type, beside a picture of the real thing: the goal a mission
works on, the page a project is making, the people in a company, what's inside your latest files. The words and the
numbers come from your own records. Pictures are taken or drawn from what is there; when there is nothing yet, the page
says what to do first.

![Missions opens with how things stand, beside the goal it works on](screenshots/missions-list-desk.png)

### The Goals scene

**Goals** shows what you're after as a bento box seen from above. Each goal and each mission has a
compartment, and what lies in it is your count: twenty-one stepping stones for a half marathon, five
of them walked. The Town shows your agents at work. This shows what the work is for.

![The Goals scene by day: a red lacquer box with six compartments. Stepping stones for a half marathon with today's step and an I did it button, two of ten parcels for customers, coins for a kiln, two sealed letters waiting, three empty places for swimming lessons and nineteen of forty bowls](screenshots/goals-scene-desk.jpg)

**With several companies, the box is the open one's**: its goals, then any that are only yours. Under the box it says how many stand in your other companies; press one to go there.

- **Read it, or press it.** Each compartment says the one thing to know, and today's step has its
  buttons right there. Press a compartment and you go inside: how far you are, today's step, what
  Bento needs to know and what comes next. Esc comes back out.
- **Letters are what waits for you**, from your Brief and anything that needs your yes. You can
  answer them there.
- **A question is answered right there**, with Bento's own answer marked. So is a step's choice.
- **It says why it looks the way it does.** Inside a goal, *Why parcels* tells you the thought behind it,
  what one of them stands for, and what changes when the next one counts. Then it asks if you would rather
  see it another way: take one of its two ideas, or say it in your words (*a road with a lamp for each one*).
- **You choose what stands for a goal**: stepping stones, parcels, bowls, pages, books, coins, plants,
  wooden blocks or letters. Bento picks from your words until you do.
- **One thing may stand for several.** 3,000 euros is thirty coins, and the compartment says each is 100.
- **Up to six compartments.** The one with a step for today comes first, and the line underneath says
  how many more there are.
- **With no goal yet**, the box asks what you want to reach.

![Inside the half marathon: 5 of 21.1 km, today's step and what comes next beside a close view of the stones in raked sand](screenshots/goals-scene-inside-desk.jpg)

![Inside a goal in the evening: why it is drawn as parcels, what one stands for, and two other ways to see it](screenshots/goals-scene-thought-desk.jpg)

![The same box in the evening, lit by a lamp](screenshots/goals-scene-night-desk.jpg)

![On a phone, the box is the first thing on Home](screenshots/goals-scene-phone.jpg)

Choose it like any scene: the name of the scene in the menu bar, or **Settings → Appearance**. Once you
keep a goal, a desktop shows it by itself. If you never chose a scene, that is the first desktop and the Town
moves to the second. If you chose one, it is the second desktop. Give a desktop another scene and it stays.

A machine with a graphics card draws it live. Anywhere else Bento takes a finished picture whenever a
number changes, which takes a moment, and until then the same compartments stand in plain colours with
the same counts. A very small machine always shows the plain ones. In a terminal: `bento goals box`, and
`bento goals box "half marathon" coins` changes what stands for a goal.

### The Plain scene

**Plain** is the simplest scene: your wallpaper, the search bar, and the widgets you pin. Choose it
from the scene menu in the menu bar or by right-clicking the desktop. Right-click → **Add a
widget…** pins one of your apps, on any scene. On Plain, new widgets go in rows under the search
bar, and an empty desktop shows **＋ Add a widget** so you know where to start.

![The Plain scene with nothing pinned: the search bar, and a card that says Pin your apps here as widgets with an Add a widget button](screenshots/plain-empty-desk.png)

![The Plain scene with two widgets in a row under the search bar: a focus timer and today's habits](screenshots/plain-widgets-desk.png)

---

## Themes

Open **Settings → Appearance** and pick a theme; the entire interface recolors instantly:

- **Porcelain** (light, the default): warm paper, white windows and ink text, with Nova's
  indigo-to-violet accent made darker so every pair passes WCAG AA (body text is AAA). The
  window you're in is white with an accent ring and a soft shadow; the rest sit back in grey
- **Nova** (modern, dark): deep ink, an electric indigo-to-violet accent carried
  into buttons and highlights as a gradient, white text on the accent, the Geist typeface,
  softer and larger corners, and its own wallpaper
- **Bento** (teal)
- **Ember** (dark — warm orange accent)
- **Ember** (light)
- **Dracula**
- **Nord**
- **Frost** (glass) · **Field** (warm light) · **Shell** (terminal) · **Aura** (voice-first)

Bento starts light. Your choice is remembered: a browser that never chose gets Porcelain, and one that was only on Nova because Nova used to be the default moves to Porcelain once. Pick Nova again in Settings → Appearance and it stays.

![Porcelain, the default look: Settings in front, ringed and lifted, Chat behind it in grey](screenshots/porcelain-desktop.png)

<img src="screenshots/porcelain-phone.png" alt="Porcelain on a 390px phone: Settings, AI providers, in the light look" width="30%">

In Porcelain a text box has a soft line and a warm fill, a dropdown shows its arrow, and the box you're typing in is outlined in the accent.

![Settings, Appearance, Office in Porcelain: Style and Office pet as dropdowns with arrows, Name on the door and Describe it as text boxes with a soft line](screenshots/appearance-fields-desk.png)

![Nova, the default look: the greeting and the prompt bar over its indigo-violet wallpaper](screenshots/nova-desktop.png)

![Chat in Nova: the violet send button, white text on the accent, the Geist typeface](screenshots/nova-chat.png)

![Nova on a 390px phone: the greeting, the prompt bar and the dock](screenshots/nova-desktop-phone.png)

In the dark themes the text, the dimmer text and the lines between things are strong enough to read
at a glance, and the menu bar, the window you're in, the sidebars and the box you type in stay solid
over a bright wallpaper. Your own messages and error cards each have a tone of their own, and the
chat's toolbar keeps its choices (brain, model, how hard it thinks) apart from the quieter actions.

<img src="screenshots/chat-dark.png" alt="Chat in Nova over the Town: the solid window, the brain and model choices, and the quiet Voice, Phone, JSON and Clear actions" width="66%"> <img src="screenshots/chat-dark-phone.png" alt="The same chat on a 390px phone, the toolbar folded into a menu" width="28%">

### Build your own

**Themes → Build a theme** builds the whole look and feel, and the desktop changes live
while you edit:

- **Colours**: pick light or dark, a background tint and two accents, and **Generate
  palette** derives every surface, border and text colour from them. Fine-tune any single
  colour after that, including the text that sits on the accent.
- **The contrast is said out loud**: "Text on surfaces 15.9:1 ✓ · muted text 9.2:1 ✓ ·
  text on the accent 7.7:1 ✓". A palette under 4.5:1 is marked, never silently saved.
- **Shape** (corner roundness), **Depth** (flat / soft / normal / deep shadows), **Glass**
  (solid / frosted / clear), **Type** (a font, or any web font, and the text size), and
  **Wallpaper** (keep yours, one of the built-ins, or one made from your colours).
- **Start from** any theme, **Save & apply**, or **Export** it as a file to share.

![The Theme Builder: a green palette generated from three colours, the contrast line, and the corners, depth and glass controls](screenshots/theme-builder.png)

![The Theme Builder on a 390px phone, every control at the tap floor](screenshots/theme-builder-phone.png)

Every control writes a token the whole desktop already reads (`--r-md`, `--el-3`,
`--glass-blur`, `--fs-base`, `--acc-grad`, `--on-acc`…). Asking your agent to "design a warm
sunset theme" uses the same names (the `create_theme` tool). A terminal has no palette or
glass, so the builder has no terminal face; asking in chat is the words-only way to build one.

### The mark

Bento's mark is a bento box that smiles: the two top compartments are happy, closed eyes and the long one below is
a smile, white on Bento's indigo. It's in the menu bar, the start menu, the boot screen, About, the sign-in and
unlock pages, the app icons you add to a phone's home screen and the Raspberry Pi's boot logo.

![The old teal triangle beside the new mark, a bento box with closed happy eyes and a smile](screenshots/brand-mark-before-after.png)

![The mark in About Bento Box AI, the menu bar and the dock, on the Town](screenshots/brand-mark-desktop.png)

![The sign-in page with the mark over the passphrase box, on Bento's indigo](screenshots/brand-mark-signin.png)

### Design-language themes

![Themes: the one in use beside a small desktop in its colours, then every theme drawn the same way](screenshots/themes.png)

Five themes go further than a palette — each one re-cuts the whole shell (surfaces, radii,
elevation, blur and type) into a different visual language:

| Theme | Language |
|---|---|
| **Bento (grid)** | flat, chunky, gapped tiles with hard offset shadows and alternating tile weights — no blur anywhere |
| **Liquid Glass** | near-invisible surfaces: the wallpaper refracts through every pane, with a bright rim holding each one together |
| **Spatial (depth)** | panes floating in a room — heavy blur, deep drop shadows, nothing opaque |
| **Claymorphism** | puffed-up clay: fat radii, a soft outer shadow *and* an inner highlight, so surfaces look pressed out of the background |
| **Minimalism** | paper: hairlines instead of shadows, one accent colour, nothing else |

Themes control tokens, not just colours: anything in a theme's `v` map becomes a CSS custom
property, so a theme can redefine `--r-lg`, `--el-4`, `--glass-blur` or `--wall` alongside the
usual hues. The agent can create themes of its own with the same reach — see
[Models & Appearance](models.md).

### Effects: what glass costs, and the knob for it

`backdrop-filter` is the most expensive thing a desktop shell can ask a browser for, and the cost
**compounds**: every translucent surface makes the compositor re-blur everything beneath it, so
each window you open makes all of them more expensive. Measured with five windows open, in the
same session, on the same machine:

| Theme | frame rate |
|---|---|
| Bento, Claymorphism, Minimalism (no window blur) | 60 fps |
| Liquid Glass | 6.5 fps |
| Spatial | 6.3 fps |

**Themes → Effects** is the volume knob, and it defaults to **Automatic**:

| | |
|---|---|
| **Automatic** | full glass until the machine says otherwise. It measures real frame times with real windows open — no device sniffing, no GPU allowlist — and steps down only if it has to, telling you it did. |
| **Full glass** | every surface blurs, as the theme designed it. |
| **Reduced** | only the *focused* window is glass; the ones behind it go solid. Cost stops growing with the number of open windows. Liquid Glass went from 6.5 to 27 fps this way. |
| **Off** | no blur anywhere, panels go solid. 60 fps in every theme. The right answer on a Raspberry Pi or a VM. |

"Reduced" makes unfocused windows **solid**, not merely un-blurred: a glass window is around 66%
opaque and relies on the blur to turn what is behind it into a wash. Remove the blur and keep the
transparency and you get four windows of text legible through each other.

Flat themes cost nothing to begin with, so none of this applies to them.

### Immersive experience

**Settings → Appearance → Immersive experience** is on by default (switch it off there for
the plain desktop; the choice is remembered per browser). It is a *look*, not a theme: it lays a design
system, a scene and motion over whichever theme is on, so an immersive Dracula is still Dracula.
It was built ground-up in five phases, each judged in a real browser and by the OS's own agent:

- **A design system under it.** Body type at 15px with the small sizes lifted, radii up a step, a
  deeper elevation ladder, and one control kit — 36px fields with a drawn chevron, 32px secondary
  and 36px primary buttons, iOS-shaped switches, a glass segmented control, one card, one list row,
  unified toolbars, vibrant sidebars. The apps already share those classes, so all forty-five
  reflow from one stylesheet.
- **Icons, not glyphs.** A small stroke icon set drawn for this OS replaces ⚙ ✦ ⏻ and friends in
  the Settings rail (a coloured tile per category), the tray, the prompt bar, Chat and the deck.
  The standard desktop keeps its glyphs.
- **The desktop is a scene.** With no window open: a greeting by the hour (and by first name on a
  machine with accounts), the date, the prompt bar in the upper third with three things to try,
  and one line of what the agent is doing. The app deck leaves the desktop and becomes the wall
  (Launchpad) behind the dock's launcher button. Open a window and the scene fades; the bar stands
  down until Ctrl+Space, the brand mark, or a running turn brings it back.
- **Windows.** The focused window is a lighter, top-lit glass surface with a layered shadow; the
  ones behind it go dark and lose their border; the title bar and an app's toolbar are one band.
  Windows open with a touch of overshoot. Every panel, dock, menu and card is lit from above.
- **Spotlight and Chat.** The prompt bar's results read as sections (Actions, Apps, On this
  machine, Ask). Chat is one column: the conversation list is a drawer, replies carry an avatar,
  tool calls are cards with a status dot, the composer floats, and the empty state greets you.
- **A wallpaper that follows the day.** First light until late morning, the aurora through the
  afternoon and evening, the cold sky after dark — SVG, gradients only, sharp at 4K — and it
  drifts a few pixels against the pointer. A theme's own wallpaper, or one you picked, still wins.
- **A second scene: Movement.** The Scene picker beside the switch swaps the sky for a graphite
  plate with one big dial drawn on it, turning once an hour like a bezel, and everything the machine
  does is stamped on the dial the moment it happens, at twelve o'clock, then rides round with it: a
  tool call is a tick with its name (the name stays for seven minutes, the tick for the hour), a turn
  is an arc as long as it took and glows while it runs, every enabled workflow has a mark on the
  inner ring that lights while it runs, an activity ring creeps idle and turns while something runs,
  and the soul is the centre — the agent's name, the brain as calibre — breathing while a turn runs.
  So fifteen minutes ago is at a quarter past, and an hour of the machine's life is on the dial at
  once. Hairlines, brass and one ruby: the greeting and the prompt bar sit inside it. Drawn at most
  twenty times a second while the desktop is visible; it pauses under a full-screen or maximised
  window and when the tab is hidden, holds still under reduced motion, and uses no blur or shadow.
- **A third scene: Crew.** The same picker draws your roster instead — one small figure for every
  subagent in Team, your agent larger in the middle. They rest until something happens: a figure
  steps forward and brightens when its specialist starts working, with the tool it just called named
  above its head, and sits back down when the run ends. Nobody is ever completely still: they
  breathe, sway and blink while they wait, and hold still only under reduced motion.

  They are the same pixel-art people you see everywhere else on this desktop (see
  [Characters](#characters) below): the server draws each one once from its stored recipe and the
  stage blits frames from that sheet, scaled by a whole number with smoothing off, so they stay crisp
  from a phone to a 4K panel. The stage is also where the roster changes: a specialist made while it
  is on walks in from the edge and says **hello!**, and one whose work finished says **done ✓**. Both
  are events, not decoration. It costs what the dial costs (measured: 20 fps against a ceiling of 20,
  0.26 ms a frame, zero frames under a maximised window).

  ![The Crew scene: Aria in the middle in teal, the validator saying hello, the researcher stepped forward with fetch url named above its head, and the writer saying done](screenshots/crew-scene.png)

  **The cast is the real one.** Every figure is a subagent this machine actually has, so with none
  yet you get your agent alone and a line saying so, rather than a room of colleagues who do not
  exist. That is the same honesty rule the rest of this OS keeps: a crowd would look better and
  would be telling you something untrue about what you have.

  ![The same scene on a machine with no specialists: the agent alone, under the line "No specialists yet — ask for one and they take a place here"](screenshots/crew-scene-empty.png)
- **Two more scenes: Office and World.** Office draws the whole office behind your windows
  ([The Office](office.md)). World, which is experimental, puts your team in a small 3D place
  where they have feelings that come from what they really do, and your lead asks how you are.
  It all sleeps the moment you pick another scene ([The World](world.md)).
- **Office HQ.** The 3D office as the whole desktop: rooms around the Brain behind the prompt
  bar, the cards tappable to look inside a room, and the Office window a tap away
  ([The Office](office.md#in-3d-rooms-around-the-brain)).
- **And Mind.** Your lead as a glowing core, with Memory, Knowledge, Missions and each
  specialist around it, every memory, fact, mission and run drawn as a strand, and a spark
  running out along one whenever something actually runs. The side panels are the week in
  numbers, and **Tell me** has your lead say them aloud ([The Mind](mind.md)).
- **Toasts and panels.** A toast says what KIND of news it is before you read it: a green tick
  for something done, amber for a warning, red for a failure, the accent for anything else — worked
  out from the sentence itself, so every one of the few hundred toasts in the apps got it without an
  edit. Each has a ✕, and a thin bar that runs down while it waits; hovering holds it, and a failure
  stays on screen twice as long as a success, because it is the one you need to read. The newest is
  on top and at most three show. The notification centre is a stack of cards with a hover ✕ (always
  shown on a touch screen), an important one lit on its edge and a critical one washed red, and "all
  caught up" when there is nothing. The control centre is a set of tiles with an icon each —
  sound and brightness across, network and power side by side, notifications along the bottom — and a
  tile whose control this machine cannot offer says so instead of standing empty. On a phone a toast is the full width of the screen.

  ![Toasts in the immersive look: a green done, an accent request with a Review button, a red failure and an amber warning, each with a dismiss button and a timer bar](screenshots/panels-toasts.png)

  ![The notification centre: cards for each notification, an important one lit on its edge and a stopped mission washed red](screenshots/panels-notif.png)

  ![The notification centre with nothing in it, saying you are all caught up](screenshots/panels-notif-empty.png)

  ![The control centre: sound, brightness, network and power tiles with icons, brightness saying it is not available here, and Notifications along the bottom](screenshots/panels-control.png)

  ![Toasts on a 390px phone, each the full width of the screen](screenshots/panels-toasts-phone.png)
- **A phone gets the same system.** Home is the greeting and the prompt bar; the wall, the drawer
  and the kit all work at 390px, and every new control meets the 44px tap floor.

It is remembered by the browser, like the theme, so a phone looking at the same desktop can keep
the plain one. There is no terminal equivalent — a TUI has no wallpaper or glass — and the switch
says so.

## Characters

Everybody on this machine has a small pixel-art character: **you**, **your agent**, and **every
specialist** in Missions. It is the same character everywhere it appears — beside each message in
Chat, on the approval card when it asks for something, on its lines in Logs, on its card in
Settings → Agents, on the home line, and on the Crew stage — so you learn who is who at a
glance instead of reading names.

![Chat with faces: you, a reply from the validator in its own face, and the writer asking for approval](screenshots/characters-chat.png)

- **Generated, then kept.** A new specialist gets a character the first time anything looks at the
  roster — a skin tone, a hair style and colour, glasses or not, trousers, and a shirt colour that no
  other agent on this machine is wearing. Your agent always wears the desktop's teal. The recipe is
  stored, so adding a colleague never recolours the people already there.
- **Your agent is the lead, and dressed like it.** It wears a **blazer** in its teal, over a white
  shirt and a tie, with a gold pin, and the collar shows in every chat bubble. Specialists wear a
  shirt or a hoodie. That makes your agent the manager at a glance: on the Crew stage it stands in
  the middle, one head taller, and in the blazer. Its look is also this machine's **identity**. A
  linked team sees your agent's face and name on the request card, on the link, and at the top
  of your conversation (see [the team](team.md#talking-to-the-people-on-a-linked-team)). Each
  install draws its own agent and its own "you", so two linked Bentos never show the same person.
  The outfit is a choice like the rest (*Wears: shirt · blazer · hoodie*), and a reroll keeps it,
  so the lead is never demoted by accident.
- **Design one with AI.** At the top of the character editor, describe them: *"a calm lead
  with a grey bun and glasses, in a violet blazer"*. Then press **Design**. Your machine's
  model picks the look, but only from the same options the editor offers. Anything it makes
  up (a cape, green skin) is left out and named, so what you get is always something you could
  have clicked. It applies at once, says who designed it, and **Undo** puts back the previous
  look exactly. With no model set up, or none answering, it matches the words you used ("grey
  bun", "glasses", "hoodie") and says so, rather than claiming AI did it. The same designer is
  `bento avatar design NAME "…"` in a terminal. In chat, ask your agent ("make yourself look
  like a calm librarian"): it is the designer there, choosing through its `set_avatar` tool.
- **Change anybody.** Click a face in Settings → Appearance → Characters, or **Look** on a
  specialist's card. Every choice is saved the moment you click it and every surface changes as you
  pick; **Surprise me** is a new look in the same shirt colour. Or ask: *"give the researcher
  glasses"* — the agent has a `set_avatar` tool, gated like every other, that chooses from exactly the
  same set.
- **Yours, not a space's.** Characters live in your own database; switching project does not change
  who your colleagues look like, and another account on this machine has its own.
- **A scene can dress them.** In the [World](world.md#what-they-wear) the team wears the setting's
  clothes (yukata, spacesuits, overalls, chef whites) and can be drawn smooth instead of in pixels.
  Both are asked for with the picture and never saved, so everywhere else they are as you made them.
- **They turn round in the 3D office.** The same painter draws each character from behind and
  from the side, and the [3D office](office.md#in-3d-rooms-around-the-brain) wraps those pixels
  round a little figure of boxes. So somebody at a desk is seen from behind, and somebody walking
  past is seen side on, and it is still the same person as in Chat.
- **Only people get faces.** A flow, an app or the system is not a person, and its log lines stay
  plain. **Faces beside messages** (Settings → Appearance) turns them off in Chat, Logs and
  approvals if you would rather read text. It is remembered for your account, so somebody
  else turning faces off on the same browser does not turn them off for you.

![The character editor: a large animated figure beside skin, hair, style, shirt and trouser choices](screenshots/characters-editor.png)

![Your agent in the editor: the teal blazer, white shirt, tie and gold pin, and "Wears: blazer · the lead"](screenshots/characters-lead.png)

![Design with AI: "a calm lead with a grey bun and glasses, in a violet blazer — but give her a cape" became the look on the left; the cape is named as not an option, and Undo is one tap away](screenshots/characters-design.png)

![Logs with the face of whoever acted on each line](screenshots/characters-logs.png)

**They work together, on different providers.** Each specialist can answer on its own AI
provider, wears a badge saying which, and can talk a question through with the others in a
*huddle* — see [the team](team.md).

**In a terminal**, `bento avatar` draws the same characters in half-block pixels from the same
grid, and edits them with the server down:

```
bento avatar                       # everybody, side by side
bento avatar show researcher
bento avatar set researcher hair=pink style=bun glasses=yes
bento avatar set agent outfit=blazer    # the lead's look (shirt | blazer | hoodie)
bento avatar design agent "a calm lead with a grey bun and glasses, in a violet blazer"
bento avatar reroll writer
```

![bento avatar list: six faces in a terminal](screenshots/characters-terminal.png)

What it costs, measured with five windows open in software-rendered Chromium (the Pi case; a
laptop GPU draws a blur in a few milliseconds):

| | frame time |
|---|---|
| standard desktop, five windows | 16.7 ms (60 fps) |
| immersive, home scene, idle | 16.7 ms (60 fps) |
| immersive, five windows, **Effects → Full** | 50 ms — the focused window's blur is the whole cost |
| immersive, five windows, **Effects → Reduced** | 16.7 ms (60 fps) — that one blur goes, everything else stays |

So the Effects knob above still governs it: Automatic steps to Reduced on a machine that cannot keep
up, and the look survives the step. The parallax is never armed on a touch screen or under
prefers-reduced-motion.

---

## Hot corners

Rest the pointer in a screen corner and something happens. All four ship bound —
an unbound corner teaches you nothing:

| Corner | Default |
|---|---|
| Top left | **Overview** — every window on this desktop, laid out |
| Top right | **Control Centre** — sound, brightness, network, battery |
| Bottom left | **All apps** — the app wall |
| Bottom right | **Widgets** — the wall's other face |

Rebind any corner in **Missions → Shortcuts → Hot corners** to a desktop action, an app,
or one of your automations. The action list is the same table the keyboard uses,
so a corner can never do something a shortcut cannot.

A corner fires on *dwell*, not on touch: a pointer flying at a close button
clips the corner constantly, so nothing happens until the pointer has rested
there (180ms by default, adjustable), and it must leave the zone before it can
fire again. A quarter-disc fills during the dwell — that's both the affordance
and the escape hatch. Hot corners stand down mid-drag, while an automation is
running, and on phones, which have no pointer to rest.

The tools for whoever looks after the computer or builds Bento (Logs, Terminal, Task Manager, Train, Devices and
the rest) are one folded line on it, **Under the hood**. Press it to open them. Searching finds them either way.
A desktop you have already arranged keeps its own groups.

![The app wall: six short groups of apps on white cards and Under the hood folded to one line](screenshots/app-wall.png)

**Scrolling the desktop is off by default.** It used to open All apps on a scroll up
and Widgets on a scroll down, and on a trackpad the lightest touch was enough to flip
the screen. The two bottom corners open them now. To have the scroll back, tick
*Scrolling on the empty desktop also opens apps and widgets* on the same card. On a
phone a swipe still does it, because there is no corner to rest a finger in.

---

## Shortcuts you make (automations)

![Editing a shortcut in Missions → Shortcuts: its name and three steps, and adding another](screenshots/automations.png)

They live in **Missions → Shortcuts**, with the hot corners under them.

An automation is a **named, repeatable sequence of desktop steps**. Set one up
once, and from then on it does exactly that — every time, from anywhere.

Build one in **Missions → Shortcuts**, or just describe it:

> *"Whenever I start work: open chat and the terminal, switch to the minimal
> theme, and summarise what changed in my workspace. Call it Start work."*

A step is one of:

| Kind | What it does |
|---|---|
| `app` | open a Bento app |
| `action` | a desktop action — overview, show desktop, app deck, tile windows, voice, … |
| `theme` | apply a theme |
| `wallpaper` | set a built-in wallpaper |
| `desktop` | switch virtual desktop |
| `agent` | put the agent on a task — the model decides how |
| `tool` | call any agent or **MCP** tool directly with JSON arguments — no model in the loop |
| `python` | run Python on this machine |
| `wait` | pause between steps |

`agent` and `tool`/`python` are the two halves of the same idea. Use `agent` when the step needs
judgement ("summarise what changed today"); use `tool` or `python` when it is exact and should come
out the same way every time. A `tool` step can reach anything the agent can, including every tool
your connected [MCP servers](integrations.md) expose — so an automation can pull a Linear issue,
query a database, or hit an internal API without a model deciding how.

Both go through `/api/tool`, which means they inherit the **permission gate**: an automation gets
no more reach than the agent has, it just skips the model. Their output surfaces as a card above
the prompt bar, so a routine that computes something actually shows you what it found.

**Ad-hoc, four ways:** type its name in the prompt bar, press **Run** in the
Shortcuts tab, bind it to a hot corner, or ask the agent for it by name
(`run_automation`). The agent can also build and edit them for you
(`save_automation`, `list_automations`) — saving an existing name edits that
automation rather than forking a second one with the same name.

However it's fired, the sequence runs in one place: the server only *stores*
automations and broadcasts "run this", and the desktop performs the steps. So a
schedule, a hot corner, the palette and the agent can't drift apart.

Malformed steps are rejected when you save, not when the automation runs — an
automation replayed unattended at 7am should fail at the door or not at all.

---

## Phone, tablet, desktop

The desktop serves the same URL to every screen and adapts to the one it lands on. A tablet and a
desktop get the desktop. A phone gets a layout of its own, described next. You can switch a phone
back to the desktop layout, and the table further down is what you get then.

### The phone layout

On a phone Bento opens like a phone app. Five tabs sit at the bottom, and one thing fills the
screen at a time.

<img src="screenshots/phone-layout-home.png" alt="Bento's Home on a 390px phone: the agent and what it runs on, nothing waiting, the apps you use, and the ask bar above five tabs" width="300"> <img src="screenshots/phone-layout-apps.png" alt="The Apps tab on a phone: your own apps first with a note that each runs in its own sandbox, then Bento's apps by group" width="300">

| Tab | What it is |
|---|---|
| **Home** | Your agent and whether it's working, what is waiting for you, what is open, the apps you use most, and the ask bar. |
| **Apps** | Every app as an icon. Your own apps come first. Search at the top, ＋ to build a new one. |
| **Chat** | Your conversation with your agent, full screen. |
| **Brief** | What your missions filed for you to do or decide. |
| **More** | Settings, Permissions, the Office, Missions, Files, the Store, notifications, voice, lock and sign out. |

**An app takes the whole screen**, with a back arrow where a window's close button would be. The
phone's own back button or swipe does the same. Back puts the app away and keeps it running, so
your place is still there when you come back. Home lists what is open, and the ✕ there closes one.

**Each of your apps runs in a sandbox of its own.** Press and hold an app (or tap the shield in its
title bar) to see what it may reach: the permissions it has, what is blocked, and a door to
Permissions to change them. An app can't see your other apps, your files or your agents unless you
allowed it.

<img src="screenshots/phone-layout-app-sheet.png" alt="An app's sheet on a phone: it runs in a sandbox of its own, the three things it can do, the one that is blocked, and buttons to open it or change its permissions" width="300"> <img src="screenshots/phone-layout-app-open.png" alt="An app open full screen on a phone with a back arrow, its name and a shield in the title bar" width="300">

**A step that needs your yes** shows as a card above the tabs wherever you are, and Home counts it
under Waiting for you. A badge on Home is a step waiting for a yes. A badge on Brief is something a
mission filed. With Bento closed, [a notification](remote-access.md#notifications-on-your-phone)
can tell you instead. Turn it on under More.

<img src="screenshots/phone-layout-approval.png" alt="An approval card on a phone above the ask bar and the tabs, with what the agent said it is for, the command, and Allow and Deny" width="300"> <img src="screenshots/phone-layout-chat.png" alt="Chat full screen on a phone with a back arrow, the question, the agent's answer and the composer above the tabs" width="300">

The tabs step aside while the keyboard is up, so a composer keeps the room. Every field is 16px,
because iOS zooms the whole page on anything smaller and doesn't zoom back.

**The desktop layout is one switch away**: More → Desktop layout on this phone. To come back, open
the power menu and choose Phone layout. The choice is kept per browser. A kiosk on a small screen
never gets the phone layout: the scene is that screen.

Putting Bento on your home screen is in [Remote access](remote-access.md#using-it-from-your-phone).

<img src="screenshots/phone-layout-more.png" alt="The More tab on a phone: the agent, a card to put Bento on the home screen, and rows for Settings, Permissions, Office, Missions, Files, Store, notifications and voice" width="300">

### The desktop layout, on each size

The menu bar, dock, prompt bar, app deck and windows are all there on every size. They take a
different amount of room.

| | Phone (< 720px) | Tablet (720–1179px) | Desktop (≥ 1180px) |
|---|---|---|---|
| Windows | full-bleed sheets, one at a time | floating, draggable | floating, draggable, snappable |
| Dock | fixed bar across the bottom edge | floating, slimmed down | floating |
| Prompt bar | full width above the dock | centred | centred |
| App deck | one column of full-width groups, 4 icons across | full width, tighter tiles | multi-column |
| Launcher | full-screen sheet | popover | popover |
| Menu bar | brand + status only | no app menus | everything |
| Popovers | bottom sheets | anchored panels | anchored panels |
| Tab strips (Settings, Store) | scroll sideways; Settings' rail moves above the content | as desktop | a rail beside the content |
| Copilot ✦ | not offered — its panel needs a second column | in the title bar | in the title bar |

On a phone, Chat's list of conversations opens as a drawer from the ☰ button and closes again when
you pick one.

<img src="screenshots/chat-drawer-phone.png" alt="Chat's list of conversations open as a drawer on a 390px phone" width="300">

The classification is on the **viewport**, not the user agent, so a narrow browser window on a
laptop gets the phone layout too — which is what you want when Bento is docked beside an editor.
Touch is tracked separately (`body.dev-touch`), so a touchscreen laptop gets larger hit targets at
desktop widths and hover-only affordances such as dock tooltips stand down.

**Touch targets have a floor, and it is real size.** A fingertip is about 9mm — Apple asks for
44pt and Android for 48dp — so on any touch device every control inside a window, popover or the
launcher is at least `--tap` (44px) in both directions, and the sheet's close button is 38px. That
reflows a dense row on a phone, which is the point: on a phone that row was too dense. The
alternative — an invisible enlarged hit area around a small button — is rejected deliberately,
because two neighbouring buttons' halos overlap and whichever paints last silently swallows the
other's taps.

Anything too wide to fit **scrolls and snaps** rather than clipping: the dock, `.seg` tab strips
and Settings' rail. Snapping matters as much as scrolling — a scroller resting halfway through an
icon puts the centre of that button outside its own box, where the tap lands on whatever is
behind it.

Screen-edge surfaces pad by `env(safe-area-inset-*)`, so the dock clears a home indicator and the
menu bar clears a notch. On a phone the window sheet reserves the height of the dock and the prompt
bar, so the agent stays reachable without ever covering an app's own composer.

Resizing across a breakpoint re-lays the desktop live: windows become sheets (and go back to their
remembered geometry on the way out), the dock and deck rebuild, and popovers anchored to chrome
that just moved are dismissed rather than left pointing at nothing.

---

### Wallpaper
Bento ships twelve wallpapers: one for each design-language theme, one for Porcelain, one for Nova, and five for
the immersive look. They're **SVG**: a few KB each,
sharp from a phone to a 4K panel, and drawn with gradients rather than blur filters so they cost
almost nothing to rasterise on a slow GPU. They're part of this repository, under the same MIT
licence as the rest of it — no third-party assets, no attribution to track.

Pick a theme and its wallpaper follows automatically. In **Personalize** you can also:
- **Pin a built-in** — use one wallpaper regardless of the theme (*Follow the theme* undoes it).
- **Use your system wallpaper** — adopts the host desktop background so Bento matches your system.
- **Generate a wallpaper** with AI from a text description (saved to a local gallery you can pick
  from later).
- **Reset** to the built-in background.

Precedence, most specific first: a wallpaper file you generated or adopted → a built-in you pinned
→ the current theme's wallpaper → the default background. The wallpaper fills the whole viewport,
including behind the menu bar, so translucent chrome has something to blur.

See [Models & Appearance](models.md) for more.

---

## Keyboard shortcuts

Every shortcut is in the **Shortcuts** app (F1, `?`, or Ctrl+/). It shows the keys the way your
computer labels them, and a switch shows them for a Mac, Windows or Linux. Search it by what a key
does. Change a key in Settings → Shortcuts; the app shows the change at once, because the app, the
key handler and Settings read one table (`SC_DEFAULTS` in `29-keyboard-palette.js`).

![The Shortcuts app with the Mac keys showing](screenshots/shortcuts-app-mac.png)

**Ctrl** in a key means ⌘ on a Mac and Ctrl elsewhere (both work). **Control** means the Control
key on every computer, ⌃ on a Mac, for the keys where ⌘ belongs to the Mac.

| Keys (Windows, Linux) | On a Mac | What it does |
|---|---|---|
| Ctrl+Space, Ctrl+K | ⌘K | open the prompt bar (⌘Space is Spotlight) |
| Control+Tab, hold and tap | ⌃Tab | switch window; Shift goes back |
| Control+` | ⌃` | switch window, in any browser tab |
| Ctrl+Shift+H | ⌘⇧H | minimise all windows on this desktop; again brings them back |
| Ctrl+W · Ctrl+M · Ctrl+F | ⌘W · ⌘M · ⌘F | close · minimise · maximise the window in front |
| Alt+Shift+← / → | ⌥⇧← / → | snap the window to the left or right half |
| Ctrl+Alt+N | ⌘⌥N | a new window of the app in front |
| F11 | ⌃⌘F (the browser's) | full screen |
| Ctrl+← / → · Control+1-9 | ⌘← / → · ⌃1-9 | previous or next desktop · go to one |
| Ctrl+Up · Ctrl+Down | ⌘↑ · ⌘↓ | Spaces · arrange windows |
| Ctrl+Shift+Up / Down | ⌘⇧↑ / ↓ | all apps · widgets |
| Ctrl+Shift+A · Ctrl+Enter | ⌘⇧A · ⌘↩ | open Chat · new chat |
| Ctrl+. | ⌘. | stop the agent, everywhere |
| Ctrl+Alt+L | ⌘⌥L | lock Bento (needs a password to unlock) |
| Ctrl+Shift+S | ⌘⇧S | screenshot of the machine Bento runs on |
| Ctrl+, · Ctrl+/ or F1 | ⌘, · ⌘/ | Settings · this list |

**Keys a browser keeps.** In an ordinary browser tab, Chrome, Edge and Firefox keep Ctrl+Tab and
Ctrl+W for their own tabs, and the page never sees them. They reach Bento when it runs in an app
window, as the whole session, or in full screen: Bento's own full screen (F11 or View → Full screen)
asks Chrome and Edge to hand Tab, W and ` to the page. Control+` works in any tab. Your computer's
own keys (⌘Tab, Win+D, Super+L and so on) are never Bento's; the app lists them in their own group
so nobody hunts for a Bento key the computer always takes first.

**Minimise all** is also in the Window menu, the desktop's and the dock's right-click menus, the
prompt bar ("minimise all", "show desktop") and a hot corner. It acts on the desktop in front only.
A double-click on the desktop itself (the wallpaper, the Town or Office scene, the space between
icons) does it too, so the scene behind your windows shows; another double-click brings them back.
A double-click on a window, an icon, a widget or the dock keeps its own meaning. In Chat, a
double-click on the strip of agents over a reply, or on a huddle, opens the Office.
In the session, native windows are hidden by the compositor's show-desktop, which cannot bring them
back, so they stay minimised and their dock icons restore them.

In a terminal, `bento help keys` lists the TUI's own keys.

---

### Chat's tabs

![Chat → Huddles: the tabs above the list, with a huddle kept under its own tab](screenshots/chat-huddles.png)

![Chat on a phone: searching "orders" finds the Pi's chat under Devices](screenshots/chat-search-phone.png)

### A step in Chat

Each step your agent takes is a card in the reply. Tap one to see more: what it was asked to
do while it runs, what it did once it's done. A step waiting on you says "awaiting approval ·
tap", and tapping it brings up its approval card.

![A department hand-over waiting in Chat: its step says awaiting approval · tap, with the approval card for it below](screenshots/step-cards-desk.png)

A toast that a dialog causes (adding someone to a company, say) shows above the dialog.

![The people dialog of a company with its toast above the backdrop: sales-lead is in Research](screenshots/toast-over-people-dialog-desk.png)

## App catalog

| App | Purpose |
|---|---|
| **Agent Chat** | talk to the agent: streaming replies, tool activity, approvals, voice. The list is in tabs, **Desktop**, **Goals**, **Projects**, **Missions** (what ran on its own), **Channels** (Telegram, WhatsApp), **Devices** (Zeros and linked teams), **Huddles** and **App builder**, with a search that reads every message. A huddle is listed under Huddles and where it happened |
| **Brief** | what needs you, what waits for a decision and what is done — [The Brief](brief.md) |
| **Goals** | what you want to reach, the plan and today's step — [Goals](goals.md) |
| **Projects** | things you make, each with a team, a repository and a chat — [Projects](projects.md) |
| **Stage** | your answers, shown as maps, charts, pictures and reels — [The Stage](stage.md) |
| **Office** | watch your agents work in a comic office: they get work, walk over to ask each other and huddle — [The Office](office.md) |
| **Applications** | launch any program installed on your computer |
| **Web** | a real browser you and your agent share; your sign-ins stay — [Live windows](live-windows.md) |
| **Files** | browse your workspace; click a file to open it |
| **Terminal** | a real shell on your machine (sandboxed if enabled) |
| **Quick Settings** | sound, network, battery, and shortcuts to native settings |
| **Store** | get things. Tabs: **Browse** (the registry), **Connectors** (what's connected, and services to add), **Skills** (what your agent knows how to do), **Starter apps** and **Add your own** |
| **App Studio** | build and refine apps by describing them |
| **Task Manager** | live CPU / memory / disk, processes, open windows |
| **Profile** | what the agent knows about you. Tabs: Overview (what it knows as sentences you can put right, how it connects, and who it is), **Memory** (long-term facts it remembers), **Graph** (the knowledge graph, live) and **Soul** (its identity and personality) |
| **Telegram** | control the agent from your phone |
| **Permissions** | what your agents may do and what they did. Tabs: **Overview**, **Rules** (what each agent may do), **Apps**, **Quarantine**, **What happened** (the ledger: every decision) and **How it's decided** |
| **Oversight** | what is working, who can reach what, and a pause for everything — [Oversight](oversight.md) |
| **Devices** | the machines on your network, and what each one has — [Network](network.md) |
| **Logs** | everything the system did, in words, by the day, with what went wrong one press away. A line opens to its steps and to the rows as they were written. On a machine with accounts an admin picks the diary: their own, **This machine** (devices, links, setting machines up, the server's own work) or **Server output** |
| **Token Analytics** | what the AI cost, day by day, by LLM and by account, in money and in tokens; an admin sets the shared LLMs and daily quotas |
| **Missions** | what the machine does for you. Tabs: **Missions** (your missions and your agent's schedules), **Flows**, **History** and **Shortcuts** (named sequences and hot corners) |
| **Personalize** | wallpapers and gallery |
| **Snapshots** | restore points for the whole system |
| **Settings** | AI providers and the models on this computer, agents, autonomy, appearance, voice, sandbox |
| ▲ **About** | system information |

Details for the interactive and integration apps are in [Building Apps](building-apps.md) and
[Integrations](integrations.md).

---

## Voice

In **Settings → Voice** you can turn on:
- **Speak replies aloud.** Voice in Chat's toolbar toggles it too.
- **Dictation.** The mic in the composer types what you say.
- **Jarvis mode.** The mic in the menu bar or the prompt bar: you talk, your lead answers out
  loud, and it listens again. It listens from a small panel at the bottom left, so the rest of
  the screen stays yours while it does. ⤢ makes it full screen, and your browser remembers which.
  A sound wave shows while it listens: a flat line when it's quiet, bars as tall as your voice is
  loud. It uses your browser's own speech recogniser, and this machine's hearing (Settings →
  Voice → Listening) when the browser's can't or when you chose one there. If it can't listen,
  it stops and says why (a blocked microphone, a page on plain http, the browser's speech service
  turned off) with the fix, instead of sitting on "listening…".

![Listening in the corner with a sound wave: four short bursts of bars between flat dots](screenshots/voice-wave-desk.png)

![A blocked microphone: the panel says it is blocked and how to allow it, and has stopped listening](screenshots/voice-blocked-desk.png)

![Listening from a small panel at the bottom left of the World, the question it heard on one line, with the full-screen and Exit voice buttons beside the mic](screenshots/listening-corner-desk.png)

<img src="screenshots/listening-corner-phone.png" alt="Listening on a phone: a panel above the tabs with the question it heard, the mic, full screen and Exit voice" width="300">
- **Each agent speaks in its own voice.** When agents talk to each other (a huddle, a free
  talk, one asking another), you hear each of them in a different voice. See
  [The team](team.md#hearing-them-a-voice-for-each-agent).

Grant microphone permission the first time.

### Voice engine: which voices your agents speak with

**Settings → Voice → Voice engine** picks what turns their words into sound:

| Engine | What it is | Cost |
|---|---|---|
| **This browser** (the default) | The device's own voices, through the browser's `speechSynthesis`. Nothing to set up; the voices depend on the device. | Free |
| **Natural voices on this computer** | 38 voices that sound like people, in seven languages. One 350 MB download you say yes to (`bento voice get`), then they speak here with no key. | Free |
| **This computer** | The server's own speech: `say` on a Mac, `piper` (with `PIPER_MODEL` pointing at a voice) or `espeak-ng` on Linux, the built-in voices on Windows. Offline. | Free |
| **ElevenLabs** | The most natural voices, model `eleven_multilingual_v2`. Needs an API key. | Per character |
| **OpenAI** | `gpt-4o-mini-tts` with eleven voices. Uses your OpenAI provider key if you have one. | Per character |
| **Google Cloud** | Cloud Text-to-Speech with an API key, in the language set under Mic language. | Per character |

Whatever the engine, every agent keeps its own voice, the same one each time, and your lead
keeps the voice you pick. That pick belongs to the engine you picked it on: switching from
OpenAI to ElevenLabs does not send "nova" to ElevenLabs, which used to come back as
*400 Bad Request*. A voice your account no longer has is swapped for one it does, and a
refusal says why in words (no credits left, a key missing a permission, a key not accepted). A key is pasted once and never shown again; the page only learns
that one is set. Each line is kept on the server (the last 300), so replaying a thread
costs nothing. If an engine cannot answer, the line is spoken by the browser instead and a
toast says why, once.

The engine is the machine's setting, because the cloud ones spend money, so only an admin
can change it on a machine with accounts. On Linux, `espeak-ng` is offered under System Settings
→ Components (it is GPL, so it is asked for rather than shipped).

**Speak as it answers** (on by default) starts talking at the first sentence instead of
waiting for the whole reply, following the reply as it arrives over the socket. With
ElevenLabs (on its low-latency Flash model) or OpenAI, the sound plays while it is being
made. And while your lead is busy with something slow, it says what it is doing: "Reading
that page.", "Checking your calendar.", "Asking researcher." Only for tools that really
started, at most one line every eight seconds, and never over something it is already
saying. Code in a reply is read as "code block".

**Stop the voice.** While anything is being read aloud, a **Stop voice** button is on screen:
bottom left on a desktop, under the menu bar on a phone. Press it, or press Esc, and the
reply stops being read, including the part still arriving. The voice stays on, so the next
reply is spoken. To turn the voice off for good, use **Voice on** in the chat's header.

![The Stop voice button while a reply is read](screenshots/voice-stop.png)

![The same button on a phone](screenshots/voice-stop-phone.png)

![Settings → Voice: the voice engine](screenshots/voice-engine.png)

From a terminal:

```bash
bento voice                        # which engine, and which ones are ready here
bento voice set elevenlabs --key … # switch, and save the key
bento voice voices system          # the voices this computer has
bento voice try "hello" --agent researcher -o hello.mp3
```

## Windows stay up to date

When something changes (an app is built, a skill or a mission is added, something is installed from the
registry, a setting is saved), every open window that shows it repaints by itself. Your own change and
your agent's both count. The window you're working in isn't repainted under you, one you're typing in
waits until you leave the field, and each window keeps its scroll position.

A conversation follows new text only while you're at its end. Scroll up to read something earlier and it
stays there; **↓ Latest** takes you back. Sending a message or opening a chat goes to the end.

![A chat scrolled up while it answers, with Latest](screenshots/chat-scroll-latest.png)
