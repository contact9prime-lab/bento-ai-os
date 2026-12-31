# Design guidelines

How a Bento screen should look and read, and the small set of components every app is built from.
The components are in `agentos/ui/src/css/52-kit.css` (how they look) and
`agentos/ui/src/js/00l-kit.js` (how an app makes them). An app on the kit uses nothing else:
`tests/test_design_kit.py` refuses any other class in its file and any stylesheet of its own.

![Every component on one page, in Porcelain](../screenshots/kit-gallery-desk.png)

![The same page in Nova, the dark theme: nothing in the kit names a colour](../screenshots/kit-gallery-dark-desk.png)

![Further down: stats, a list, notes, steps and an empty state](../screenshots/kit-gallery-more-desk.png)

## What we're aiming for

Calm, clear and a little bit warm. A screen should feel like a good notebook: lots of room, one
obvious thing to do, and nothing that's there only to decorate. When in doubt, take something away.

1. **One thing per screen.** A page answers one question ("what are my projects?", "what is this
   project?"). Anything else is a tab, a link or another page.
2. **Content first, chrome last.** The title and what the thing is come first, its numbers and
   actions next, settings and details last.
3. **One primary action per view.** It's the only filled, coloured button on the screen. Everything
   else is a secondary or a quiet button.
4. **Colour means something.** The accent is for the primary action, the tab you're on, focus and
   links. Green, amber and red are for status, always with a word next to them. A thing may have
   its own tint (a project's kind, a company), used on its mark and a soft wash behind its header,
   never on text.
5. **Words are short.** A title, one line under it, and the rest behind an ⓘ or in the docs.
   Sentence case everywhere. No ALL-CAPS labels.
6. **Show the thing.** A page about a goal, a mission or what waits for you opens with a picture of
   that thing, counted (`gbPic`, the same drawing as the Goals scene). A picture nobody can count or
   name is decoration, and stays out.
7. **It works under a finger.** Every control is 44px tall on a touch screen, rows wrap instead of
   squeezing, and a phone gets one column.

## Tokens

The kit reads the theme's tokens (`--bg`, `--bg2`, `--txt`, `--acc`, `--acc-grad`, `--on-acc`,
`--ok`, `--warn`, `--err`) and mixes everything else from them, so it holds on every theme, light
or dark, plain or immersive.

| | Values |
|---|---|
| Type | Titles and section names are set in Fraunces (`--k-face`): title 36 (28 on a phone), 44 beside a picture, section 21. Everything you read or press is the theme's own type: body 14, small 13 and 12, weights 400, 600 and 650. |
| Spacing | A 4px grid. 28px page padding (16 on a phone), 24px between sections, 20px inside a card. |
| Radius | Controls 10, cards 16, a tinted header 20, chips and the segmented control round. |
| Depth | Cards sit flat with a hairline and a 1px shadow. Only something you can press lifts on hover. |
| Motion | 120 to 180ms ease-out on hover and press. Nothing moves on its own forever. |
| Height | Controls are 36px, or 44px under a finger. |

## Components

| Component | Builder | Use it for |
|---|---|---|
| Root and page | `kRoot`, `kPage` | The scrolling root of an app (class `k`) and its centred column. |
| Header | `kHead` | The top of a page: an eyebrow, the title, one line, a mark, up to two actions, quiet facts. `tint` gives it a soft wash in the thing's colour. |
| Header with a picture | `kHeadPic` (through `kHead` with `pic`) | A page about one thing that has a picture: the picture runs to the edge, the words stand beside it at 44px, above it on a phone. The title says what somebody wants to know first ("5 of 21.1 km."), the name goes in the eyebrow. |
| Tabs | `kTabs` | The parts of one thing. Words with a line under the one you're on, scrolling on a phone. |
| Stepper | `kStepper` | Where a wizard is: numbered steps, the one you're on lit, done ones can be gone back to. On a phone only the current step keeps its name. |
| Logo | `kLogo` | A service's own icon, from its own site, or its letter on a colour that is always the same. Only beside the thing it belongs to. |
| Logos | `kLogos` | Several of them as the picture of a page about what is connected. |
| Service | `kConn` | One service in a list: its logo, who makes it, one line, how it stands, and the one thing to do next. |
| Shelf | `kShelf` | A few compartments that are always in the same place and the same order, with how many each holds and the newest. For things somebody comes back to find. |
| Section | `kSec` | A titled group with one line under the title and its own actions on the right. |
| Card | `kCard` | A thing or a group of fields. With `on` it's pressable and lifts on hover; `selected` rings it; `tint` washes it. |
| Grid, split, stack, bar | `kGrid`, `kSplit`, `kStack`, `kBar` | Layout. `kBar({stay:true})` keeps the page's one button in reach on a long page. A grid fills columns at a minimum width; a split is two columns that become one under 860px. |
| List and row | `kList`, `kRow` | Rows inside one card divided by hairlines, each with a lead (a face, a mark), a title, a line and quiet facts on the right. `acts` puts buttons beside a row that opens, for the one thing it waits for. |
| Button | `kBtn` | `primary` (one per view), secondary (the default), `quiet` (a link-like action), `danger`. `size: 'sm'` for inside a row. |
| Field | `kField`, `kInput`, `kSelect`, `kCheck` | A label above, the control, a hint below. |
| Typing kept | `kKeep`, `kUsed` | A page is drawn again when what it shows changes. `kKeep(root)` before drawing, and what it returns after, keep a half-typed word, the caret and the focus. `kUsed(field)` when a button has used it. |
| A press kept | `kHeld` | Nothing is drawn again while a finger or a mouse button is down. `if(kHeld(key,redraw))return;` at the top of whatever draws a page: it is drawn once the press has landed. |
| Choice | `kSeg`, `kChoices` | A few short options (`kSeg`), or options that need a sentence each (`kChoices`, cards). |
| Chip | `kChip` | A fact or a status. A status chip (`ok`, `warn`, `err`) has a dot and a word. |
| Stat | `kStat` | One number and what it counts. Pressable when it opens the place it counts. |
| Empty | `kEmpty` | Nothing here yet: an icon, a title, a line and the one action that fills it. |
| Note | `kNote` | A sentence that needs saying, with its tone. |
| Faces | `kFaces`, `kFace` | Agents' faces from the one painter (`avatarSrc`). |
| Fold | `kFold` | One line that opens to more: the whole of a long text, what was already handled. Never something a person has to see. |
| App icon | `kAppMark` | One of the person's own apps, with the icon the dock draws for it. |
| Search | `kSearch` | A field with the magnifier inside it. The caller waits a beat after typing before it looks. |
| Sheet | `kSheet` | One decision that needs more than yes or no (change a project, choose what deleting takes), over everything, closed with Esc or a tap outside. |
| Canvas | `kCanvas` | A framed surface the app draws on (a graph, a chart), `height` tall, with room for zoom buttons in its corner. Always beside a list of the same things in words. |
| Plan | `kPlan` | A thing being made, as its parts: finished ones solid, the one being made now lit, the rest in outline. The state is said in words on each. |
| To do | `kTodo` | A plan of two to five steps inside a card, with "You" on the ones only the person can do. |
| Waiting for you | `kAsk` | One thing only the person can answer: what it is, a line about it, the answers beside it. Never more than what is really waiting. |
| Course | `kCourse` | A number on its way to a goal: the number large, the band it was expected in, the line of what happened, and the same numbers as a list. |
| What it's doing now | `kNow`, `kTrack` | The first thing on a page about something that works by itself. A few words say the state (Working, Waiting for your yes, It has a question for you, Asleep until 14:20), the tone and the icon say it before they're read, and what the person has to answer is inside it. `kTrack` under it is the round it goes through, with the part it's at lit. `small` for the same words on another page. |
| How far, and what holds it up | `kGauges`, `kHolds`, `kSeek` | Inside `kNow`, under what it is doing. `kGauges` is two to four small gauges side by side, each a name, its number in words and a thin bar: smaller goals reached, the number, the time left, today's AI. `kHolds` lists what holds it up, most pressing first, each with how long and one button that goes to it; with nothing in the way it says so in one quiet line. Never more than three rows, the rest are counted. `kSeek` brings the thing a button names into view and marks it for a moment. |
| One thing and what is under it | `kNest` | A list where the first row is the whole (a goal) and the rows under it belong to it (its missions), hanging from a rail. The head opens the whole; each row opens itself. Use it where a flat list would leave whose a row is to its small print. |
| Where a page sits | `kThread` | The chain a page belongs to, top down: the goal, the smaller goal, the mission. Each part before the last is a door to itself and may show how far it is; the last is the page you are on. Use it wherever one thing is part of another and both have a page. On a narrow page the parts stack. Never more than four parts. |
| A plan | `kRoad` | A path of three to six stages: what is done, the one it is on with what shows it is done, and what comes after. Across on a wide page, down on a narrow one. A stage is days or weeks, never a single step. A stage with `on` opens when it's tapped. |
| Steps as they happen | `kTrail`, `kClock`, `kTick`, `kLasts` | Each step of a piece of work, oldest first: who, what, on what, what came of it, how long. The one being done turns and counts. Older ones fold into one line. The page counts the time, so nothing is drawn again for a second hand. |
| What it's thinking | `kThoughts` | One look at a time, newest first: what it saw, what it weighed up with the chosen one marked, why, what it expected and what happened. The last two are open. |
| Asking about it | `kTalk` | A question and its answer, over and over, beside the box that asks the next one. |
| Somebody else's card | `kHold` | A card another part of Bento draws (an approval), placed on this page so there is one of it. |
| Loop | `kLoop` | Something that goes round: each part with where it stands, the one it is at lit. Pressing a part opens what it did there. Where there is little room every part keeps its name and one line says how the lit one stands. |
| Log | `kLog` | What happened, newest first, with why under a line that opens. With a `lead` (a face or a mark) before the words, `pic` for a picture of what was made, and `more` as a function for what is only worked out when it's opened. |
| Day by day | `kDays`, `kDayName` | Something told by the day: the day beside what happened in it, above it on a phone. |
| Amounts | `kAmounts` | Two to eight numbers of one kind and unit, each with its name, a thin bar and the number in words. What something costs, how many came by which way. Over time, use Bars. |
| Bars | `kBars` | One measure over days: thin bars in the accent, the largest one named, a line that reads out the one you point at, and the same numbers as a list. Never two measures on one drawing. |
| Figures | `kFigures` | Who a page is about, standing in its header: whole characters from the one painter, each with a name. |
| A number in a sentence | `kSpell` | "Two things", "14 things": words up to twelve. |
| Stage | `kStage` | A picture (a preview) on one side and the words about it on the other, one under the other when it's narrow. |
| Chat and aside | `kChat`, `kAside` | The person's own chat pinned to one conversation (the same thread as Chat), kept beside a page's content on a wide screen. The chat panel is the one part the kit doesn't draw itself. Moving it into a repaint would send it to its top, so `kAside` calls `kChatBack`; call it yourself when you place the panel another way. |
| A page and its chat | `kBeside`, `kShow`, `kDuoFit`, `kLay` | A page about one thing that has a chat (a goal, a mission, a project), with either one in the middle. Two columns as tall as the window, each scrolling by itself. Put the page on screen with `kShow(root, page, key)`: it writes only the page's own column again and never moves the chat, so the chat keeps its scroll and what is being typed. A narrow page puts the page first. |
| Parts of a page | `kTabs` with `live` | One thing at a time. `n` counts what is in a part, and `live` puts a dot on the one something is happening in, with the words a screen reader says. |
| Frame | `kFrame` | A page shown inside the app, always sandboxed, with its address on top. |
| Code and steps | `kCode`, `kSteps` | Monospace text, and things that happen in order with where each one is. |
| Meter | `kMeter` | How far along something counted is: the words above, the filled bar below. Only for a real number with an end. |
| Chat that is being typed in | `kChatBusy`, `kChatCursor` | A page with a chat beside it asks `kChatBusy` before it repaints (it waits while somebody types) and puts the cursor back with `kChatCursor`. |
| The one thing a page is about | `kHead({strip})`, `kCard({big})` | When a page has one thing for the person now, its head steps back to a strip and that thing is the large card under it. One big card on a page. |
| Something finished to take away | `kCopy` | A text ready to paste: its name opens it and Copy takes it. |
| Flow | `kFlow`, `kLines` | What happens, top to bottom: each part a card on a line, pressed to read about it. `state` marks a part done or running. |
| A number a day | `kDayBars` | A number a day, split into two or three named parts: the quiet one at the bottom, the one that matters at the top. Each day says its numbers when it's pointed at, tapped or reached by keyboard, and the same numbers are a list below. |
| Gate | `kGate` | A fixed order something goes down until one step answers. Close together, numbered; the step that answered is lit in the colour of its answer, the ones after it step back. |
| Reach | `kReach` | Who reaches what: names on the left, kinds of thing on the right, a line for each pair. Picking one keeps its lines and says the rest beside it. A narrow page keeps both lists and drops the lines. |
| Side list | `kSide` | The other things like this one, beside the one that's open. Gone below 1180px, where the back link does its job. |
| Words | `kWords`, `kInLink`, `kLinks` | Text somebody wrote, kept as they wrote it, a link inside a sentence that opens what the sentence names, and a card's "For …" line. |
| Long text | `kDoc`, `kDocParts` | Something written in Markdown (a guide, a soul), set to be read: 72 characters to a line, headings in Fraunces, tables that scroll. Text nodes only. `kDocParts` is the list of its parts to put beside it. |
| Photo | `kPhoto` | A real picture of the thing on its card (`kCard` with `pic`): what an app looks like, what a file holds. One that isn't there takes itself away. Never a stock picture. |
| App picture | `kAppPic`, `kAppPicNew` | What an app looks like: its mark first, its picture over it once there is one. The server takes it (`apppic.py`). |
| A theme | `kThemePic` | A small desktop in a theme's own colours. |
| Inside a file | `kPeek` | What a file holds, small: the picture, the first page of something Bento made, the opening words of a text. |
| Played or shown | `kPlayer` | A picture, a video or a sound at full size, in a sheet. |
| Team | `kRooms` | A company or a team as a bento box: a compartment for each department in its own colour, its real people sitting in it. The picture at the top of a company's page and on its card. |
| Inline | `kInline` | A root inside another app's screen (setup's mission step), with no scrolling or background of its own. |
| Icon and mark | `kIc`, `kMark` | Icons come from `UI_ICONS` only. A mark is a rounded tile in a thing's tint with one icon. Its ring turns while somebody is at work on the thing. |

`kGallery` draws every component on one page (the picture at the top). `kEl` (a tag, a class and its text) is what the others are made of. An app calls it only with a kit class,
for an element no builder covers (a plain wrapper).

## Rules for an app on the kit

- The root has the class `k`; every element is made by a builder; every class is one of the kit's.
- No stylesheet of its own, and no `style` but a custom property (`--tint`, `--min`, `--side`, `--h`).
- Text nodes only. A name, a goal, a commit message or a memory is never markup.
- If you need something the kit doesn't have, add it to the kit (and to this page, and to the
  gallery), not to the app. A component is worth adding when a second app would use it.

## Which apps are on the kit

Projects, the knowledge graph, Missions, Goals, the Brief (with Suggested and How I'm doing), the
Store, App Studio's start page, Docs, Profile, Logs, the Timeline, Token Analytics, Oversight and Permissions (its consent screen still writes its own markup). `KIT_APPS` in `tests/test_design_kit.py` is the list.

Settings, Chat, App Studio's editor and the Registry's own cards (get, publish, account) still
write their own markup out of the older shared classes. `agentos/ui/src/css/53-kit-older.css` draws
those classes the way the kit draws its own, so they look like the rest while they move over. A new
screen never uses them.
