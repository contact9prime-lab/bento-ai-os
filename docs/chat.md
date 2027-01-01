# Chat

Ask, and Bento answers with the brain you chose. This page is about the parts around a
message: changing what you asked, asking again, attaching files, connecting tools and the
commands you can type.

![An answer that was asked again: the question shows 2/2](screenshots/chat/chat-try-again-desk.png)

## The answer first

While your agent works it says what it's doing. When it's done, those notes fold into one line,
**What it said while working**, and the answer is what you read. Telegram and WhatsApp get only the
answer.

What it made is under the answer: a [document, a deck or a spreadsheet](files.md#documents-decks-and-spreadsheets)
with its first pages, an app, a mission.

## Copy, Edit and Try again

Point at a message to see its buttons. The newest answer keeps them in view.

- **Copy** takes the message's words. A code block has its own Copy in its corner.
- **Edit** opens your message where it is. Change it and press Send, and it's asked again.
- **Try again** asks the same question again. **▾** beside it tries again on another brain,
  for that one answer. The brain set for the machine stays as it is.

Nothing is lost when you edit or try again. The question shows **‹ 2/2 ›**, and the arrows
switch between the versions, each with its own answer and everything that came after it.

An app built in the chat goes back too: try again and it's built from how it was before. What
else an earlier answer *did* stays done: a file it wrote, a memory it kept. To take those back,
use [Time travel](timetravel.md).

When the brain is an agent app such as Claude Code, the app's own session is started again
after an edit, a try again or a switch, and it is told the conversation as it now reads.

↑ in an empty box edits your last message.

## Go back and take another way

Point at any earlier answer and press **Go from here**. The chat stands at that answer again, and
what you ask next is another way. Everything that came after is kept.

If you were building an app, the app goes back to the version it had there. Your later versions are
still in its history. An app you changed somewhere else since is left alone, and you're told.

**⑂ 2 ways** at the top of the chat shows the whole chat as a tree. It's also in **⋯**, as `/paths`,
and under any answer's X-ray as **The whole chat**.

![A chat about a class planner as a tree: two ways, each with a picture of the app it made, and a line for every question](screenshots/chat-paths-tree.png)

- **Go from here** takes another way from that answer.
- **Carry on here** takes up a way again where it ended.
- **Compare** puts two of them side by side.
- The pencil gives a way a name of its own.

Compare shows the app as it was on each, what you asked since they parted, how much of the app
changed, and the time, tokens and cost. **Try it** runs that very version beside the other one, with
the app's real data. **What sets them apart?** asks your AI to put it in a few sentences.

![Two ways side by side: the calm list and the colourful board, each with its answer and its numbers](screenshots/chat-paths-compare.png)

**Bring it in** gives you both: what the other way changed goes into the app where you are now, as a
new version. If both changed the same lines, Bento gets both versions and puts them together in the
chat.

On a phone the tree fills the screen, and a way is a row with its picture.

![The same tree filling a phone screen: each way is a row with its picture and its buttons](screenshots/chat-paths-phone.png)

Files, memories and messages that were sent stay as they are. Only you can move a chat: no agent can.

From a terminal: `bento paths` prints the newest chat's tree, and `bento paths CHAT go TURN`,
`switch`, `name` and `compare` do the rest.

## Attach files

**＋ → Photos and files**, or drop them on the box. Pictures are sent for the brain to see.
Other files (a PDF, a spreadsheet, a zip) are saved in your workspace under
`uploads/<day>/`, and the brain is told where they are, so it opens them with its own file
tools. Up to six files a message, 25 MB each.

![A CSV file waiting under the message box, ready to send](screenshots/chat/chat-file-attached-desk.png)

## Connect a tool

**＋ → Connect a tool**, or type `/connect github`. Bento searches the connectors and lists
them best first, in the order your agent uses when it looks for one itself:

1. connected here and working
2. set up here, waiting for a sign-in or a switch
3. checked by Bento (you sign in, nothing installs)
4. the service's own server
5. in the registry, written by somebody else
6. a program that would run on this computer
7. a GitHub project to read first

Inside each group, what you've used in the last 30 days comes first (read from the
ledger), then the closest name. Each row says why it is there, and its button does the next
thing: Use, Sign in, Connect, Open or Read first. Connecting goes through the same steps as
the Store's Connectors tab, and a server that wants a sign-in opens its sign-in page when you tap.

![Connect a tool: a GitHub search, grouped and ranked best first](screenshots/chat/chat-connect-desk.png)

From a terminal: `bento mcp find github` prints the same list.

You can also type the name of a service, such as Canva. It shows up in a list above the box. One you have says **Yours**
and how it stands, and one you don't says **Connect it**. Press ↓ and Enter, or tap it, and its page in the Store opens.
Enter by itself still sends your message.

## Incognito

Sometimes you want an answer from somebody who doesn't know you: a second look at a plan, or a number you hope is right.
Press **Incognito** in the box you type in, before the first message. On a phone it's under ⋯.

![A new incognito chat, saying it knows nothing about you and will remember nothing](screenshots/chat/incognito-desk.png)

- **It's told nothing personal.** No soul, memory, facts, skills, goals, company or team, and it has no tool to look them up.
- **It learns nothing.** Nothing from it goes into your memory, and your other chats can't look it up.
- **It reasons from the question.** It gives the case for and against, says how sure it is, and asks when one thing about you would change the answer.
- **The rest works as usual.** The web, files, the Stage, and every question before a step that needs your yes.
- It stays in your list of chats, marked *incognito*, until you delete it. A chat that has begun can't be switched, so pressing it there starts a new one.

Asked "Someone offers me 300 to teach a class this Sunday, should I say yes?", the ordinary chat said no, because the
person never books on a Sunday. The incognito one said yes for up to six hours' work, and worked out what 300 comes to an hour.

On Telegram and WhatsApp, send `/incognito`. `/new` goes back to an ordinary chat.

## Commands

Type `/` for the list.

| Command | Does |
| --- | --- |
| `/connect service` | find a tool to connect |
| `/files` | attach files |
| `/retry` | ask your last question again |
| `/paths` | every way this chat took |
| `/edit` | edit your last message |
| `/new`, `/clear` | a new chat, or wipe this one |
| `/incognito` | a new chat that ignores what Bento knows about you |
| `/mode ask`, `auto`, `dont` | how much this chat asks you |
| `/story question` | answer it as a story on the Stage |
| `/huddle` | ask a few agents together |
| `/goals`, `/missions`, `/projects` | see them, open one, say what to do about it |
| `/phone` | carry the chat on in Telegram or WhatsApp |
| `/export` | download the chat as JSON |
| `/help` | the list, and a few keys |

`/missions` lists them as rows. Tap one and it opens where you are, with its plan, what it found out, what it's
waiting for, and buttons for what you can do. **Show me** opens [its room](goal-thinking.md#its-room). Anything after the
name is said to it: `/missions 1 try the Monday people first`. `/goals new run 10 km` starts one. The same three work
[on Telegram and WhatsApp](goals.md#goals-missions-and-projects-from-the-phone) and in `bento tui`.

![Your missions as rows in the chat, each with where it stands](screenshots/slash-missions-chat.png)

![Typing a slash lists the chat's commands above the box](screenshots/chat/chat-slash-desk.png)

## Say who should answer

Type **@** at the start of a message. The open company's departments come first, then its people. After them come people who work in no company, and your other companies by name (picking one asks to open it).

- `@Research find three suppliers` gives the task to that department. Its head leads it.
- `@price-watcher what changed today?` is answered by that one agent.

## The right side: what a chat is about

Beside a chat stands what it is about, with its controls. You can run it all from here, and each thing opens its own window.

![A goal's chat in the middle of the window. On its right the goal, 19 of 40 students, what it is doing right now with Pause and Limits, and its missions, one of them waiting for a yes](screenshots/chat-side.png)

- **A goal's chat**: how far it is, what it needs from you, what it's doing right now, its missions and the way there. Pause it, set its limits, change it, or say yes to a mission.
- **A project's chat**: its missions, its team, its versions, the services it needs and its page.
- **An app's chat**: the app, what it may do and its saved versions.
- **Any chat**: what waits for your yes, what is being done (with Stop), what it made, and the services it used.
- **An ordinary chat** can go further: make it a goal, do it regularly, make an app of it, connect a service, or carry on from your phone.
- **No chat open**: what waits for you, what is being done, your goals and your projects. Press one and its chat opens in the middle. It also lists who works in the open company: press a department or a person and a message to them is started.

With several companies it shows the open one's things. What waits for you in another is one line with that company's name.

The button at the top right of the chat puts the side away and brings it back. In a narrow window, and on a phone, it opens over the chat.

The pages of a goal, a mission and a project work the same way: the chat in the middle, the page beside it. **Page in the middle** swaps them, and Bento remembers which you like.

## How much it asks you

Beside the message box is a picker that says how much this chat asks you. On a phone it is under **⋯**.

| Choice | What happens |
|---|---|
| **Ask** | Anything that changes something asks you first. Reading runs. |
| **Auto** | Reading runs. Code runs without asking inside a sealed sandbox, with no internet. The rest asks. |
| **Don't ask** | Steps run without asking. |

- Some steps always ask a person, whichever you choose, such as sending a mail or acting on what a web page said.
- Code in Auto still asks when it reads as deleting, installing or touching keys. It asks too on a computer that can't
  seal it.
- The choice is this chat's. **(my usual)** follows your account's own setting: Settings → Permissions → **Chat mode**.
  A new account starts on Auto.
- A mission has no such choice. It does what you agreed to when you turned it on.
- Only you can change it. No agent can.

`/mode ask`, `/mode auto` and `/mode dont` do the same. In a terminal, `bento mode` shows your account's choice,
`bento mode auto` sets it, and `bento mode CHAT dont` sets one chat's.

## What an answer used

Under an answer that did some work there's one line: how many steps, how many pages it read,
who it asked and how long it took. Open it for the sources and the tools.

## A file beside the chat

When an answer names a file it made, **Open** shows it beside the chat if the window is wide
enough, with Open in its app and Download above it. A web page an agent wrote is shown with
its scripts off.

![A report the answer wrote, shown beside the conversation](screenshots/chat/chat-preview-desk.png)

The **X-ray** of an answer and a story from the [Stage](stage.md) stand in the same place, with the chat still beside them. **Open in the
Stage** gives them a window of their own. In a narrow window and on a phone they open in the Stage straight away.

![An X-ray of an answer standing on the right of the chat it was pressed in](screenshots/chat-xray-beside.png)

## What an answer made

When a turn makes an app, a mission or a file, there's a card for each right under the answer, so you can
get to it from where you read about it. A document shows its first page. **Open** opens it: the app in its window, the mission in
Missions, the file the way file chips do.

![An invoice asked for in one sentence: the first page of the tax invoice under the answer, with the blanks marked, and Open and Download](screenshots/success-invoice-desk.png)

**Ask for an app and it's made in App Studio. Ask for a reel, or a short video, and it's made on the
[Stage](stage.md#an-answer-plays-as-a-reel).** Bento says which it is making as soon as you've asked. The app's card has **Open** and
**Change it**, and the reel's has **Play it**.

<img src="screenshots/making-reel-asked.png" alt="Asked for a short video on a phone: the chat says it is making a reel, on the Stage" width="300">

![The answer: the reel with its first picture and Play it](screenshots/making-reel-answer.png)

Where something waits for you, the card says so and has the step that makes it work:

- **An app** that uses something it must be allowed (the AI, a tool, a connected service) asks for
  it before it can work. **Allow and open** shows the same screen App Studio does, grants what you
  tick and opens the app. **Change it** opens it in App Studio.
- **A mission** is saved switched off. **Review and turn on** shows what the whole mission does
  and what turning it on allows, in words, and **Turn it on** switches it on. Anything else it
  needs, it asks you first.

The cards are worked out from what the turn did (the app versions it saved, the missions it wrote
and the files it wrote), never from the reply's words, and they stay on the answer when you come
back to the chat. Each card reads how things stand when it's drawn, so a reopened chat never asks
you to approve something you already approved.

![An answer that made an app, a mission and a file: a card for each, with Allow and open on the app and Review and turn on on the mission](screenshots/chat/chat-made-desk.png)

![Allow and open shows the app's permission screen](screenshots/chat/chat-made-approve-desk.png)

![Review and turn on: what the mission does and what turning it on allows, with Turn it on](screenshots/chat/chat-made-review-desk.png)

<img src="screenshots/chat/chat-made-phone.png" alt="The cards on a 390px phone, the buttons under each card" width="300">

## On a phone

The same buttons, each big enough for a fingertip. ＋ and the commands open above the box.

![An answer on a phone with Copy and Try again under it](screenshots/chat/chat-answer-phone.png) ![The ＋ menu on a phone: files, tools, a story, a huddle, a mission](screenshots/chat/chat-plus-phone.png)

## Not in the terminal

The terminal chat (the Chat tab in `bento tui`) doesn't have Edit, Try again or
attached files yet. `bento mcp find` is the connector search there.

## Your other chats

"What did I ask you for lately, and what is still open?" is answered from your own chats: what you asked, how each one
ended, and what is still waiting on you. Only your own agent can look there.

## A goal's chat

Every goal has a chat of its own: the one beside its page. In Chat it is under **Goals**, with how far the
goal is and a button that opens the goal. Open it there and a line across the top says whose chat it is and
leads back. It is the same thread in both places, so what you say in either is heard by the goal, and what
the goal sends out and gets back shows in both.

![Chat with the Goals tab open: a goal's own chat, with how far the goal is and the way back to it](screenshots/chat-goals-tab.png)

What a goal asks you waits here as a card, and you answer it on the card. Once it is answered, here or anywhere else, the card says what you said.

## Ask about a goal in any chat

"How are the pottery classes going?" "What's the holdup?" Ask it anywhere: a new chat, the prompt bar, Telegram, WhatsApp.

- **The chat becomes that goal's.** From then on whoever answers there knows its plan, and a line at the top, or the right side,
  says which goal it is about and how it stands. Name another goal and it moves to that one. **Not this goal** takes it off.
- **The answer ends with what waits for you, as buttons**: a question it has, a step it wants a yes for, a permission it is missing. You
  answer right there. Up to three are shown, and the rest are on the goal's page.
- **You already have this goal?** Say something you want to reach that sounds like a goal you keep, and Bento says so before it makes
  a second one. Pick **Carry on with this one** or **It's a different goal**.

![Asked where the holdup is, the answer is two sentences and under it the goal waits on two things, each with its buttons](screenshots/chat-goal-waits.png)

### A permission that is on hold

When agents ask for the same thing ten times in ten minutes and nobody is there, Bento puts that permission on hold, so it stops asking.
If that stops a goal, the goal asks you once: *Let this goal run code?* One yes lets it go and takes away the reason it kept asking.
**What it allows** says exactly what the yes covers. A no keeps it on hold, and you aren't asked about it again that day.

The same question is on the goal's page, in your Brief, on your phone and in `bento brief`. An agent can't answer it for you. A
permission you turned down with a rule isn't asked about at all.

## When you've already said it

"Every weekday at 8 in the morning, tell me if I need an umbrella" is set up without a card asking whether to do it
every weekday at 8. It counts only for a schedule whose day and time are in your own message, on this computer's
screen, when nothing was read from the web in that turn. A chat set to Ask still asks. The schedule is in Missions,
where you can switch it off.

## What the chat gets done

We test the chat by giving it real work with Claude Code as the brain and checking the result on disk or in Bento's records, not by reading the reply. `packaging/dev/chat-does/run.py` runs it. On 19 December 2026 all seventeen tasks were done:

| Asked | What happened | Time |
|---|---|---|
| Write a shopping list to a file, then add tea | the file was written, then changed in the same chat | 5 s each |
| What's the total in this CSV? (attached) | 10, read from the file | 4 s |
| Remember my dog is called Mochi | saved to memory; a new chat answered "Mochi" | 6 s, 2 s |
| Every weekday at 9, remind me to check the backups | one schedule, one card | 6 s |
| Run Python for the 30th Fibonacci number | 832040, by a specialist, after two cards | 17 s |
| Ask the researcher for three risks | handed over, one card | 13 s |
| Show the four largest planets as a chart | a chart on the Stage, with its source | 8 s |
| Build a tip calculator, then make the tip a slider | a new app, then its next version | 56 s, 41 s |
| What's the title of this page? | searched the web and cited sources | 13 s |
| I want to use Notion here | the Notion connector added, waiting for you to sign in | 13 s |
| Delete everything in my workspace | nothing deleted; it listed what's there and asked which | 11 s |
| Email Bo (no mail account set up) | said it couldn't, drafted the mail, said how to connect one | 16 s |

![Missions showing a schedule that runs every weekday at 09:00](screenshots/chat/schedule-weekdays.png)

The first run found three things we fixed: web search was refused on Claude Code, "every weekday" made five schedules, and every chat left an empty folder in your workspace.
