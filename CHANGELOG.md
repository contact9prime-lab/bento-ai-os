# Changelog

## 0.159.3 — 2027-01-02

For developers: `packaging/dev/reel/daily/peak.py` films Highstair for the daily video, with a camera that goes where it is told and several browsers sharing the work, and `box.py` films the Goals box of a real server, putting its stones, coins and books down one by one. Nothing in the app changed.

## 0.159.2 — 2027-01-02

- **Bento works the setup out itself.** When your sentence fits no ready setup, the AI reads what you want and
  what this computer has, says back what it understood, and asks only what it still has to check, up to three
  questions with a suggested answer each. Then it drafts the whole setup: the company and its people, the goal
  and its first steps, the missions, the apps, whether a website is worth starting, the services the work runs
  on, and the rules. Code reads every part of that draft, and what it drops is named on the card. A yes makes
  exactly what the card showed. Missions still start switched off and nothing is connected, sent or spent.
  If the AI doesn't answer, you pick from the ready setups.
- **Every plan asks what Bento should make first**: a website for the company and each app, as ticks. A tick is
  your own message to Bento in Chat after the yes, so a project still shows its card first.
- **"Set it up" on Home no longer answers "that isn't next any more".** The first press opened the page to
  finish and put the offer away, but the card stayed, so each press after it was refused. An offer that only
  opens a page now stays until the thing is made, and pressing again opens the page again.
- **A company that already keeps a goal isn't offered a second one.** After a setup from one sentence, Home
  offered the goal and also "work on what it's for", which made another goal out of the company's one line.
- **A goal drafted for a company is told what the company is**: its name, its line and what each department
  does. "Run everything" for a marketing company came back as a goal about nothing in particular.

No release notes were written for this one; the commits since 0.159.1 are what changed (`bento update` lists them).

## 0.159.1 — 2027-01-02

Two things a test run with the real Claude Code found in a setup made from one sentence.

- **The people who work with a service can use it.** A setup named its services on the card and gave them to nobody, so with Supermetrics connected the Campaigns department answered that it had no tool for the numbers. Now the departments that work with a service hold it, and the card says which. It is still no permission: nothing is connected by the setup, and every call is decided where it is made.
- **The plan page says what each part does.** It opens with a count of each thing, then one card each for Goals, Company, Missions, App Studio, Projects, Connectors and Rules. An app you tick is built right after your yes.
- **A new account doesn't open on the last person's windows.** One browser kept one list of open windows for everybody, so a new account opened on the page the admin before it had left. Windows are kept per account now, and signing in as somebody else clears what the last person left.
- **A goal's step that says it isn't finished stays open.** A department handed back "This step isn't done", and the step was ticked because the run had ended well. Bento now reads what the work says of itself. Such a step is tried again the next day, and then said.

## 0.159.0 — 2027-01-02

- Setup's first question now reads your sentence for a ready setup. "I'm a freelance marketer and I want more clients" lights up the setup, Start shows its questions and the plan, and Set it up makes it and opens the goal.
- An answer your sentence already gave is chosen for you, in the page and in `bento intent`.
- Your first company keeps the desktop you have (Porcelain on a new machine). A second company still gets a look of its own.
- **Start from what you want.** Asked for as "it all starts with the intent: who are you, what do you want to do … we have built the building blocks, now integrate them based on the user's intent". Say it in a sentence, such as "I'm a freelance marketer and I want more clients". Bento picks the setup that fits, asks at most three short questions and shows one plan: the goal and its steps, the people, the regular work, the services it usually runs on and what can be built later. One yes makes it. This first step is in a terminal (`bento intent`); the setup screens come next.
- A yes sets things up and permits nothing. The company is new and the one you had is kept. Its missions start switched off, no service is connected, and every permission is still asked where it is used.
- **A freelance marketer's company**, among the ready ones: campaigns, new business and money, with a Monday plan, a morning ads check, Friday reports, a pipeline, follow-ups and invoices.
- Words that fit no ready setup make no plan and say so. Building one from your words comes in a later step.
- **Designs:** `docs/design/intent-first.md` and `docs/design/intent-groundwork.md`, with Google's Drive, Sheets and Docs connectors as tested on 2 January.

## 0.158.0 — 2027-01-01

- **A security check of everything added since 4 December, and a check of every guide.** Asked for as "check if all the documentation has been updated and security wise everything is perfect". Nothing was found for somebody with no account. Twelve things were found past that, and all are fixed: [the check](docs/security-audit-2027-01.md).
- **On a computer with several accounts**, one person's missions, schedules and reminders were sent to every signed-in account. They go only to their owner now. Pasting a GitHub token in Settings is each account's own too, and kept in its vault.
- **Goals:** an order can't slip past a yes you gave in advance, and a colleague the mission asks is held like the mission itself. **Go all in** no longer leaves a lasting permission behind, and asks before its code may run with your own access on a computer with no sandbox.
- **If you pressed Go all in on 0.157.0**, look in Permissions → Rules → What you said yes to for lines that say "from Go all in", and take back any you don't want.
- After reading a web page or a mail, code in the sandbox can't change a project's git hooks, build settings or editor tasks.
- A schedule in a text you pasted no longer answers for a card. An agent asks before it rewrites what a schedule does.
- **Guides:** about 45 pages corrected and the eleven translated front pages with them. New sections on how much a chat asks you, on what holds a goal that works by itself, and every setting in `config.json`. The README's pictures are new. A test now fails when a guide names a page, a command or a setting that isn't there.
- Fixed: a new computer called its agent Aria the second time setup ran.

## 0.157.0 — 2026-12-31

- **Chat knows you again.** Reported as "the chat experience is degraded over a period of time, I'm not sure why". Bento's own rules had grown until your memory, facts, skills and connected services no longer fitted behind them, so since about 24 December Claude Code was told none of it. What it knows now comes before the rules and is never cut. The same seven questions went from 5 right to 7, from 97 seconds of waiting to 37, and from 31 look-ups to 2.
- Memories and skills are picked for the question even with no local model to rank them, and a skill you name ("the weekly numbers") is used.
- **Goals hear you too.** Something you say in any chat ("never on a Sunday") now reaches a goal's thinking each time it thinks. It was read once, when the goal began.
- An answer's X-ray says what it was told, and `bento context "question"` shows it in a terminal.
- **Incognito chat.** Asked for as "an incognito mode to ignore these personalizations, so it can be very rational". It's told nothing about you, learns nothing, and argues both sides. It stands beside the model in the chat box, and it's `/incognito` on Telegram and WhatsApp.
- **Go all in on a goal.** Asked for as "do not stop, go all in to get me my results, it keeps on popping". No daily limit and no pop-ups. It decides small things itself and tells you, goes on without what it may not do, and keeps watch once it's reached. Posts, messages and money still wait for you.
- **Limits** on a goal's page now also shows what's on hold, with a button to let it go.
- Fixed: a script that only named your own workspace was said to reach Bento's own data, so it asked every time.

## 0.156.0 — 2026-12-31

- **Pick Claude Code's exact version.** Reported as "for the Claude Code, I don't have an option to select the model with the versions". The list now has each family's newest and its versions: Opus 5.6, 5.5, 5 and 4.8, Sonnet 5.6, 5.5 and 5, Fable 5.2 and 5, Haiku 5.5. It's the same list for the chat, a specialist, a backup, `/model opus 5.5` on a phone and `bento brain` in a terminal.
- The menu bar shows the version you just chose, not the one that gave the last answer.

## 0.155.0 — 2026-12-31

- **A chat is a tree you can go back into.** Asked for as "go back up and take another route … like the GitHub branch but in the chat". **Go from here** under any earlier answer takes another way from it, and what came after is kept. An app built in the chat goes back to the version it had there.
- **⑂ 2 ways** shows the whole chat as a tree beside it, with a picture of the app each way made. Carry on with any of them. It's also one press up from an answer's X-ray, and `/paths`.
- **Compare two ways side by side**: the app on each (and you can try both), what you asked, what changed, time, tokens and cost, and what sets them apart in your AI's words. **Bring it in** merges one into the other.
- Try again on an app builds it from how it was before, not on top of the first try.
- Fixed: a long chat's summary went on remembering what an edit had taken out.
- `bento paths` in a terminal.

## 0.154.0 — 2026-12-31

- **Ask any chat what holds a goal up, and answer it there.** Reported as "the chat should be intuitive enough to ask for the permissions if missing". An answer about a goal now ends with how it stands and a button for each thing it waits for: a question, a step, a permission on hold. It works in a new chat, the prompt bar, Telegram and WhatsApp.
- **A permission on hold asks you once.** Agents that asked ten times with nobody there were put on hold, and nothing ever asked again. The goal now asks *Let this goal run code?* on its page, in your Brief and on your phone. One yes lets it go and takes away the reason.
- **A chat moves to the goal it's about.** Its plan is known from then on and its status is on top. Say something you already have as a goal, and Bento says so before it makes a second one.
- **X-ray and Stage stories open beside the chat**, with a button for a window of their own. A phone opens them in the Stage.
- **A goal's Study is a summary first.** Reported as "the findings is all very verbatim". One sentence, three to five findings with their numbers drawn and what each changes, then the subjects. The notes and sources are one press away, and a number that isn't in the notes is never shown.

## 0.153.0 — 2026-12-31

- **Highstair, a town that looks like a photograph.** Asked for as "the town must go through these renders to make it look real". A hill town under the mountains at the blue hour: a sky worked out from the sun, clouds with depth, snow where slopes can hold it, a river that runs round its rocks, cloth flags in your departments' colours, and the last pink light on the peaks. Open it from Towns. Your own town doesn't change until you do.
- **More departments, more town.** Asked for as "we need to add more objects to the towns". Each department brings what its work is about (Research an observatory, Sales market stalls, Operations a crane), more with more people, and the town gains something for everybody with each one added.
- In towns seen from in front, name labels no longer cover each other.

## 0.152.0 — 2026-12-30

- **Claude Code in Bento is on the model you'd get in a terminal.** Reported as "Claude is running on 5.6 Opus locally, but in Bento it's running on 5.5". Claude Code keeps a chat on the model it began with, and Bento carries your chats on, so each one stayed on whatever was newest the day it started. With nothing chosen, Bento now names your own setting or your plan's newest every time. What you chose in Bento still wins.
- **Every app is built for a phone and for a desktop, and tried on both.** Asked for as "the app that is being built has to be built for phone as well as desktop". A finished build is opened at 390 px and at 1180 px, with its example in it and on its tabs, and what doesn't fit is fixed before you get it.
- **Apps you already have are better on a phone.** Of twelve built earlier, nine had buttons too small for a finger and eight made an iPhone zoom in. None do now.
- **App Studio shows an app as a Window, on a Phone or as its Widget.**
- Claude Opus 5.6 and Sonnet 5.6 are offered for an Anthropic key.

## 0.151.0 — 2026-12-30

Reported as "when I tell Bento to build an app it builds an HTML file, and a reel should be made on the Stage", "it delays the work till tomorrow", and, with a picture of a goal, "the chat on the right doesn't allow me to scroll … I am not able to click on study … there is too much happening here".

- **Ask for an app and you get an app; ask for a reel and you get a reel.** An app is made in App Studio and a reel on the Stage, whoever in the company would have picked it up, and Bento says which one it's making straight away. With real Claude Code: an app took 74 to 137 seconds with no questions, where it was over 330 seconds and six approvals. Three of three reels were made, in 21 to 35 seconds, where it was one of three.
- **Allow and open**: one button under the answer allows what the app uses and opens it. **Change it** opens it in App Studio, and **Play it** plays a reel.
- **A goal starts today.** While its questions wait for you, Bento gets on with the work your answers can't change. Given two goals and no answers, it had its questions ready and work out within three minutes, and a first draft back within eight. **You choose, start now** lets it settle the open questions itself.
- **A goal's page shows one thing at a time**: Now, Study, Thinking, Missions, Results, Files, More. Each part of the round it goes can be opened, and a dot marks where it is. Now holds only what is going on and what waits for you, with the yes on it.
- Fixed: **the chat beside a goal, a mission or a project scrolls.** News on the page took the chat out and put it back every few seconds. It isn't touched any more, it ends where the window ends, and it goes back to its first message; it used to stop at the last twelve.

## 0.150.1 — 2026-12-30

- **A question you answered stops waiting in the goal's chat.** Reported with a picture. Its card now says Answered and what you said, wherever you answered it, and older ones are put right too. One that still waits is answered right there in the chat.
- **@ starts with the open company**: its departments, then its people, each department's head first. People in no company come after, then your other companies by name.
- **A department you filled by hand can be given work.** `@Research` was offered and then refused with "has no desk yet". It's given one the first time, switched off, so every step still asks.
- **The right side of Chat follows the open company**: its people, its projects and what waits there. What waits in another company is one line with its name.
- Fixed: the goal's picture was an empty box beside its chat while the goal's own page was open.
- The side says once that a goal needs your yes to start, with the button on that card.

## 0.150.0 — 2026-12-30

Asked for as "Chat can be more intuitive with Chat on the centre and actions on the right … everything I should be able to control through that and open their own panels too".

- **A right side in Chat**: what the chat is about, with its controls. A goal's chat has the goal beside it: how far it is, what it's doing this minute, Pause, Limits, its missions with your yes, the way there. A project's has its missions, team and
  versions. An app's has the app. Any chat has what waits for your yes, what's being done, what it made and the services it used.
- **With no chat open** the side holds what waits for you, what's being done, your goals and your projects, one press from each one's chat.
- **An ordinary chat can go further from there**: make it a goal, do it regularly, make an app of it, connect a service, carry on from your phone.
- **The pages of a goal, a mission and a project** open with their chat in the middle and everything else beside it. One press, Page in the middle, swaps them, and the choice is kept.
- Everything on the side opens its own window too. The button at the top of the chat puts the side away; on a phone it opens it over the chat.

## 0.149.0 — 2026-12-30

Asked for as "the connectors look very simple, it needs to look professional with their logos" and "I should have an option of signing out".

- **Connectors, redesigned** (Store → Connectors): what you have comes first, each with its own logo and how it stands, then everything you can connect, by what it is for.
- **Every connector has its own page**: questions to ask it, what it can look up, what it can change, how often it was used, and which missions and agents use it.
- **Sign out**, at the top of its page. Bento forgets the sign-in and tells the service to end it. It stays signed out until you sign in again.
- Switch off keeps the sign-in; Remove takes it off your list.
- Type a service's name in Chat and it's offered above the box: yours with how it stands, or Connect it.
- Fixed: adding or changing one connector could make the others ask you to sign in again.
- **Fixed: the Goals scene showed other companies' goals.** With several companies it now holds the open one's, then what is only yours, and its letters count the same way. The others are named under the
  box, one press away.
- In the terminal: `bento mcp list` says how each stands and how much it was used, `bento mcp signout NAME`, and both work on a machine with accounts.

## 0.148.1 — 2026-12-30

- **Signing in to a service works whichever address you opened Bento at.** Reported with Higgsfield: after allowing it, the browser ended on `{"error":"sign in required"}`. The service comes back to
  `127.0.0.1`, and a page opened at `localhost` or this machine's network address isn't signed in there. The browser is now sent on to the address you started from, and the sign-in finishes.
- Signed out in between? Bento's own sign-in page comes up, says why, and finishes the service's sign-in afterwards.
- The box asking you to paste an address closes by itself when it isn't needed.
- The same fix covers signing in to Railway.

## 0.148.0 — 2026-12-30

Asked for as "it doesn't have an option to have speaker narration, which is missing" and "it should have different voices".

- **A narrator you choose, on every reel**: a card under the player says who reads it, with a switch to turn it off. The words land as they are said and the music steps back under the voice.
- **38 natural voices, free**: American, British, Hindi, Spanish, French, Italian and Portuguese, women and men. One yes to a 350 MB download, then they speak on your computer. Tap ▶ to hear
  your own first line in a voice before you choose it. They can be your agents' voices too (Settings → Voice).
- **Different voices in one reel**: give any line a voice of its own, so two people can talk.
- **Your own voice**: the lines come up one at a time, you read, and the recording is cut to them. A recording you made elsewhere works too.
- **Have it read by a service you connected**, price first, like the music.
- A line you change after it was recorded is never spoken with the old words.
- `bento stage reel ID --voice "a British man" --make`, `bento stage reel voices`, `bento voice get`. In chat: "have a British woman read it".

## 0.147.0 — 2026-12-30

Asked for as "it needs more content more animations and more visuals and better music", then "use the higgsfield if available or generate locally" and
"create library of the reels that can be put to the registry".

- **Music from recorded instruments**, written for each reel: lo-fi, uplift, house, cinematic, funk, acoustic, trap or jazz. It builds, lifts where the story turns and
  ends on a last chord, and the picture changes on its beat. **Another tune** makes a new one. **My own song** finds your song's beat and cuts to it.
- **Things move as they would**: a clock rings, a ship sails, a bulb flickers on, a hammer comes down. The camera is always going somewhere, and the cuts are new.
- **More to look at**: maps that travel, a line that climbs, two sides, moments with dates, a share of a hundred, a chat, a quote, several objects together, and your own clips.
- **Look the facts up first**: your AI reads about it on the web before it writes, and every fact is kept with who says it and a link.
- **15, 30, 60 or 90 seconds, two other first lines to choose from, and a series** of 3 or 5 that follow on from each other.
- **Have it made by a service you connected**: a song, a clip or a picture from Higgsfield, Runway, ElevenLabs or any other whose tools can. The price comes first and nothing is made until you say yes.
- **A look of your own from a few words**, with your colours, letters, music and name in the corner. Publish it, or take one somebody else made: Store → Registry → Reel styles.
- A card you opened in the Store stays open while something else changes. A publish elsewhere used to redraw the list and close it.
- `bento stage reel new --find --seconds 60`, `bento stage reel style --say "…"`, `bento registry push reel NAME`.

## 0.146.1 — 2026-12-29

For developers: `packaging/dev/reel/daily/maker.py` films Bento making a reel for the daily videos, two so far, with a thumbnail. Nothing in the app changed.

## 0.146.0 — 2026-12-29

Asked for as "the stage has to be built like a reel factory".

- **An answer opens on the Stage as a reel**: one line a shot, the words that matter set large, one real object, a cut on the beat. It is cut from the
  answer's own scenes at once, with no AI call. **Pictures** goes back to it scene by scene.
- **Nine looks**: Poster, Cut-out, Studio, Pop-up, Gallery, Podium, Scrapbook, Screen and Loud. Tap one and the same reel is redrawn in it.
- **Reels**, a new tab on the Stage: say what it's about, or pick an answer or a goal. Bento writes it, and you change any line, picture, shape or look, by hand or in words.
- **Real videos**: 1080 across, 30 frames a second, H.264 and AAC, with music, sounds and your agent's voice. Tick several looks to make them all. A caption and hashtags are ready to copy.
- **It comes to your phone**: say "make it a reel" on Telegram or WhatsApp and the video arrives there. `bento stage reel` does it from a terminal.
- A line with a number nobody gave is left out, and said. Everything is drawn on your computer: no video service and nothing uploaded.
- **Your own picture** can stand in any line. Free photographs can be looked up once Wikimedia has the contact address it asks for, set from the same place.
- 105 photographed objects and three typefaces come with Bento for it (CC0 and the Open Font License).

## 0.145.0 — 2026-12-29

Asked for with two pictures of a goal: "why is bento waiting so much of time in the goals to reach to the next step, I mean somethings can be done" and
"why is it checking for 9th Jan target today".

- **Bento starts its own steps as soon as it can.** A date in a goal's plan was read as "not before". It is now "by": research dated tomorrow starts
  today, up to three steps at once with a different person on each, and a step that needs another starts the moment that one is back.
- **Each step says what it waits for**: another step, or its own day and why. **Start now** starts one that is waiting (`bento goals now`, or say so in chat).
- **A check is asked on its day**, or sooner when the work it judges is finished. Before that the page says there is nothing for you and what Bento is doing.
- **"Not yet" before a check's day is no longer a miss.** It was recorded as one, and the plan was rewritten because of it.
- A plan you already have is sorted once by your AI: what each step really needs. With no answer, dates and plain words decide.
- At most eight steps of a goal start early in one day, and a small machine does one at a time. A step still asks for everything it asked for before.
- **A goal with no mission says so, and asks for one**: on its page, in its chat, in the Brief and on your phone, with what a yes means. Not now is
  left alone for three weeks. Asked for as "did it setup a mission to check the trade?" and "I dont see any linkages with the mission and neither it is asking".
- **A step names the mission that does it**, and opens it. A goal's page says what Bento did today, what it is on and what is next.
- In a goal's chat Bento knows when nothing is running, says so when asked, and can start a mission from your yes there.
- A goal's heading no longer ends in the middle of a word ("net profit per….").
- "Look now" works while Bento is busy with a step: it looks when that step is back.

## 0.144.0 — 2026-12-29

Asked for as "not very convinced about the goal and mission connection, can you make it best ux", "goals chats are not shown in the chat window, are
not connected", "the goal may decide to make an app too as well if it works out well", and, with a picture of a chart cut off on the Stage, "look at the
stage it so horrible when the looks were made the best".

- **A goal and its missions are one thread.** On the goal, **Way and missions** shows the smaller goals as a road; pick one and it lists the missions
  sent for it: out now, waiting for your yes, and what came back. The card at the top that says missions are out links to each of them.
- **A mission opens in the goal's own window**, beside the goal's chat, and Back is the goal. Its page starts with where it sits: the goal and how far
  it is, the smaller goal, this mission. When it is back, the page says what the goal made of it and what the goal sent next.
- **Missions lists each goal as a heading** with its missions under it. Two goals that sent out a mission of the same name are told apart.
- `/missions` on Telegram and WhatsApp, and `bento mission show`, say the same: the goal, the smaller goal, the mission.
- **A goal's chat is in Chat**, under a tab called Goals, with how far the goal is and a way back to it. It is the same thread as beside the goal.
- **A goal can offer an app** when something it does has worked and would be used again. It asks first and builds nothing before your yes. The app is
  built in the goal's chat and then stands under Built on the goal's page.
- **On the Stage a picture is always shown whole.** A picture drawn for a narrow Stage stayed on when the window was made wide: blown up, its top
  cut off, soft, its labels one word a line. It is now fitted again at once, drawn for the new shape, and kept clear of the words under it.
- A card in a goal's chat no longer shows the pipes of a table a mission handed back. It says what came back in words.
- On a phone, Chat's New chat button is a fingertip tall.

## 0.143.0 — 2026-12-29

Asked for as "the limits should be an option in the goals, I am getting the limits hit again and again".

- **Limits** on a goal's page opens its limits as a choice: how much AI it may use in a day (Small, Standard, Large or no daily limit) and how often Bento looks at it (24, 96 or no daily limit).
- One save can also change every other goal you have going, and keep the choice for the goals you start from now on.
- "Stop asking me this" now stops asking. It takes that daily limit off for that goal. Before, it doubled the number, so the same question came back at twice it, and again after that.
- The question says what each answer does, and Limits puts a limit back.
- With no daily limit the goal's page says how much AI was used today, with no bar to fill.
- What a goal posts, sends or spends keeps its own limit and still asks you. Your AI plan's own limit still applies.
- Only you change limits: the page, the terminal, or your answer to "carry on?". No agent can take one off, and a plan Bento drafts can't either. Each change is a line in the Ledger.
- In a terminal: `bento mission limits NAME --limit tokens=none --limit looks=96`, with `--all` and `--new`.

## 0.142.0 — 2026-12-29

Reported with a goal on INDmoney whose next step was a sheet to fill in by hand: "instead of connecting to mcp it is throwing issues … those things are not getting thrown back at me to check … the connection seems missing", and "the connections should be done through the agents … the goal is the orchestrator and it has company to work on its behalf which is led by the lead agents and agents have executors".

- A goal knows the services it names (INDmoney, or any connector of yours by its name) and how each stands here: connected, not signed in, switched off, not answering, or not connected yet.
- Bento's part of your next step is now done by the agent whose step it is (the specialist it fits, a department's head, or your lead), with the goal's connected services in its executor. It reads what the step needs and the card says who read it from where. Before, that part could only think and search the web, so it never saw a connected service and made a form to fill in by hand.
- While getting a step ready that agent only reads. Whoever does one of Bento's own steps for the goal holds its services too, and anything that changes something still asks you.
- When a service can't be used, the goal says so above everything else, with Connect, Sign in or Open Connectors. The same line goes into the Brief and onto the goal's record, and leaves the Brief by itself when the service works.
- An error from a service comes back to you in its own words, with Try again. It is read from the ledger, so nothing an agent was refused is lost.
- Once the service works, Bento's part of the step is made again with it. That includes steps made ready before this version.
- Your lead hears how a goal's services stand whenever you talk about that goal, and is told not to work round one.
- `bento goals` lists each goal's services with how they stand.
- "about 1 minutes" on a step now reads "about a minute".

## 0.141.0 — 2026-12-29

Asked for as "for different goals we should be able to assign different groups on the channels to avoid flooding the place".

- A goal can have a chat of its own on Telegram or WhatsApp. Its questions, today's step, what Bento did and what failed go there, and everything else still comes to your own chat.
- On Telegram, say `/here pottery class` in the group. `/here not pottery class` brings it back, and `/here` alone says what talks there.
- The bell on a goal's and a mission's page opens the choice: whether it messages you, and in which chat on each phone. It shows the group's name once one is chosen.
- A mission follows its goal unless it has a chat of its own.
- Only your own chats are offered, and the chat is checked again every time something is sent. If the group goes away, that goal's news comes back to your own chat.
- Everyone in that chat reads it, and only you can answer. Somebody else's tap on a button does nothing and tells them so. Outside your own chat, a WhatsApp number answers nothing.
- Each chat has its own hour's limit, so a busy goal in its group doesn't use up what your own chat may hear.
- Settings → Channels → What Bento tells you lists every goal that talks somewhere else, with Back to my chat. In a terminal: `bento channels news --place "GOAL=GROUP"`.
- `/mute` and `/here` with a goal's name now find it when Bento works on that goal. Before, the goal and its mission of the same name counted as two things and neither was found.

## 0.140.0 — 2026-12-28

Asked for as "the experience of the Goals isn't the best, there is just too much happening … clean up without removing things and showing the progress or where it is stuck", and "that should be the user's choice" about set-up counting towards the day's AI.

- A goal's page opens with one card that says where it stands: what it is doing, how far it is, what it needs from you, and what holds it up. A question or a yes is answered inside that card.
- **Held up by** lists at most three things, each with the button that deals with it: a yes that waits, a limit that stopped it, a mission that came back unfinished or has been out a long time, a goal out of reach at this pace.
- What it is doing now, the way there, who is on it and how it is going are tabs under the shelf. Nothing was taken away. The same goal's page went from 2.8 screens to 1.8 on a desktop.
- A goal's page keeps its place when it reads its data again. Before, it jumped back to the top after every answer and every mission's news.
- A yes that waits beside its mission further down has a **See it** button on the top card, which takes you to that mission.
- Telegram, WhatsApp, `bento mission show` and your agent in chat say the same "how far" and "held up by" lines.
- Whether setting up counts in the first day's AI is your choice: a tick box when you start a goal and under Ways and limits, `bento mission limits NAME --limit setup=no`, and an answer on the limit question when a goal stops on the day it was set up. No agent tool can choose it.

## 0.139.1 — 2026-12-28

Found by running a goal about shares for real, with Yahoo Finance prices and Claude Code as the brain.

- Bento's page reader can read Yahoo Finance. It called itself by an old name in a form Yahoo turns away, so every read came back "Too Many Requests" while a browser got the prices. It now says "BentoBox", its version and bentoboxos.com, the way a well-behaved reader does. Nothing about you is in it.
- A site that turns Bento away is said in words, with what to try next. Before, an agent saw "Too Many Requests" and tried again.
- A goal keeps what you said, word for word. Before, your agent's summary of the finish was cut at 200 characters in the middle of a sentence, so a rule such as "hold one or two shares" could be lost, and the goal spent its first question looking for the rest of its own wording.
- A finish that is too long is cut at the end of a sentence.
- When a goal moves to a finish that counts something else, its count starts again. Before, a goal that went from dollars to trading days read "1,000 of 41 dollars".
- A site this computer's network blocks is said once, in words. Before, a goal's agents tried each blocked site again and then spent about 450,000 tokens working out how to change the network settings.

## 0.139.0 — 2026-12-28

**Find everything a goal has, in one place**

- **One shelf on every goal's page, always under its title:** Files, Built, Findings, Remembered. Each says how many and the newest, and opens right there. A spreadsheet a mission made is first in Files.
- **What it's trying to do now** is said whole: the smaller goal, when that counts as done, why now and what follows. Under it is **who is on it**, and what each agent is doing this minute.
- **Everything a goal runs is in its chat.** A mission that goes out, comes back or fails shows there, live while it works, with its files to open.
- **A card for a script explains the script.** What it does in plain words, what it reads and saves, whether it goes online or deletes anything, and its main lines. Nothing in the card scrolls. One yes covers the scripts a mission saves in its own folder.
- **From Telegram and WhatsApp:** `/goals`, then its files, findings, who is on it and what it thinks. A file arrives when you tap it. **Talk about it here** makes that chat the goal's own.
- **A goal stopped by a limit always asks you**, on your phone too: carry on now, wait until tomorrow, or stop asking. Before, it often went quiet until the next day.
- **The clip pop-up is gone.** Drama is still in All apps, and never interrupts.
- An answer you give on your phone moves the goal at once. Before, it could wait up to a minute.
- A mission that ran out of time says so in words and keeps the parts it finished. Long steps get 45 minutes instead of 25.
- In Missions, a paused goal is a line with the way to it, and a mission that waits for a yes says what the yes does.
- Fixed: a goal's picture could turn into a blank box. A belief about a day that is over is no longer the first thing you read. Study answers show without stray `**` marks.
- Security: what your agent hears about a goal that has read web pages is marked as coming from outside, or left out of its instructions. Before, two ways in were unmarked.

## 0.138.1 — 2026-12-28

**A service you signed in to stays signed in when Bento restarts**

- **INDmoney, Notion and the others no longer ask you to sign in again after a restart.** Bento kept the sign-in but forgot when it ran out, so it sent an old one, was refused and started over. It renews it by itself now.
- A sign-in your vault can't open yet (you chose *only while I'm signed in*) is waited for. Before, a new sign-in could be started over the top of it.
- Some services don't let an app renew a sign-in. Zerodha's Kite is one, so it still asks you when its own session ends.

## 0.138.0 — 2026-12-27

**Goals think, missions do**

- **A goal is where the thinking is.** It studies, sets smaller goals on the way, asks you what only you can say and decides what comes next. Its page reads from the top: how far it is, what needs you, the smaller goal it's on, the way there, and what Bento thinks.
- **A mission has one order.** Its page says what it was sent to do, everything its people did, what it handed back and what the goal made of it. A goal can have three out at once, and it goes on thinking while they work.
- **Change the goal and see what that does before anything moves.** Each mission carries on, changes, stops or is new, and nothing happens until your yes. A message that was ready for the old goal is taken back and written again. Say it on the page, in chat, from your phone or in the terminal.
- **Smaller goals are yours to change too.** Add one, reword it, say it's reached, or have Bento work on it now.
- **Missions of your own stay on their own.** *Join a goal* lets a goal hear what one brings back. It never changes or stops it.
- **Missions lists what is out for your goals first**, with the yes button right there, then your standing jobs.
- **Agents can read Word documents, spreadsheets and decks** in their folder. Before, they got unreadable bytes.
- **A button you press always takes.** Typing something and then pressing a button could be lost when the page was drawn again in between.
- **What you ask for goes past a goal's own look limit.** With the day's looks used up, *Do it now* was noted and then nothing happened until tomorrow. Now it's done, and when the goal itself runs out with something to weigh it asks *Carry on today?*
- **A numbered list in a chat keeps its numbers** when something stands between the points. They all read 1.
- What you had running carries on: its plan, what it learned and what you allowed are all still there.

## 0.137.0 — 2026-12-27

**A goal and a mission have their room in the new Stage**

- **It stands in a place that suits it**: a dark room of light for money and technology, the Moon for space, a deck over open water, paper by a window for history, books and crafts, and a bright studio for everything else. Before, every one was wood and paper.
- **Change the scene** in the room picks another place. *Let Bento choose* goes back.
- **What you're counting stands out**: a bar under the title, and in the dark each thing you've reached is a block of light.
- **The room is at the top of a goal's page**, small. Tap it and it opens.
- Telegram and WhatsApp get the same room with a goal's or mission's news.

## 0.136.0 — 2026-12-27

**Ask a goal for something, and its page shows what happens to it**

- **It answers in the same second.** The moment you send something in a goal's chat, the top of its page says Bento is on it, with a ring that turns, a clock and the step it's at. Before, it said "Bento is on it" with nothing moving until an answer popped up.
- **Your own words stay on top while they're on their way**: Asked, Read, You check, On it, Result. After your yes it names the step it's doing for you and lists what its people do, and then says what came of it.
- **The page no longer waits for you to leave the chat box.** With the cursor resting there it drew nothing new.
- **A change you asked for comes first**, before an older thing that was already waiting for your yes.
- **What it understood is never cut off in the middle of a sentence**, and the change itself is the headline.
- The stage a plan is at turns while somebody is working on it. The mission's page, the Goals scene, your phone and the terminal say the same.

## 0.135.0 — 2026-12-27

**The Town: turn it, move over it, walk in it**

- **Drag to turn the Town** and see it from any side. Up and down looks from higher or lower. The wheel, a pinch or **+** comes closer to the spot you point at, and from there a drag or the arrow keys move you over it. **⤢** is the whole town from the front again, exactly as before.
- **Walk** takes you down to the street: arrow keys or W A S D, a drag to look round, a click to walk to a spot. Buildings open as you step up to them, walls and water stop you, and Up lifts you over the roofs. On a phone there's a stick for your thumb.
- **The water moves**, by day and at night. In half a second it now changes about twice as much of the picture by day, and eight times as much at night in Emberwick.
- **Smoother.** While your hand is on it the Town draws as fast as the screen allows, and a card that can't keep up gets a softer picture until you let go. At rest shadows are drawn again only when something moved: 439 thousand triangles a picture in Emberwick, where it was 715 thousand.
- With your computer's Reduce motion on, the Town stays still, water included.

## 0.134.0 — 2026-12-26

**What you ask to see now stands in a world of its own**

- **"Show me the best cafés in Bangalore" takes you there.** The city's real roads, lakes and parks, by day or lit up at night, with a cup of coffee on every place. Tap a name to go down to its street. A bowl, a bed, a book or a temple stands for other kinds of place.
- **Directions and Google Maps on every place.** Drive, walk, take the bus and train or cycle, or one trip past all of them. Bento never asks where you are.
- **The Stage's buttons say what they do.** Show me round goes from place to place, and keeping, saving and sending a story are in one list.
- **Every subject has a place that fits it**: the Earth from orbit for a map of the world, the Moon for space, a dark room of light for money and technology, open water, a bright studio, and paper for history and recipes.
- **It comes by itself, with the answer**, and there's nothing to press. **✦ Make it BIG** has Bento draw one for your question alone.
- **On a phone** lists, timelines and tables stay easy to read. Telegram and WhatsApp get the same pictures.
- Years on a chart no longer have a comma, and a price has its sign in front.

## 0.133.1 — 2026-12-26

- The filming script for a daily video, `packaging/dev/reel/daily/winter.py`: the Town as Emberwick, a mission's room and its sealed letter. Nothing changes in the product.
- The videos' narrator can be Supertonic as well as Kokoro (`voice.py --supertonic`), with several takes of each line.

## 0.133.0 — 2026-12-26

**The six ready-made towns, rebuilt as places**

- **Lantern Bay, Rosewall, Blossom Vale, Sunstone Wells, Frostlight and Copper Reach** now look as rich as Emberwick. You see each from in front, under its own sky and at its own hour, with something of its own on the hill: a lighthouse with a turning beam, a pink palace with balloons, a great tree in flower, a gold-domed desert citadel, a timber hall under northern lights, copper domes on a lagoon.
- **Any town of yours can have one of these views.** Press **Towns**, then **How it looks**, then **View**. It goes with any place, houses and colours. In a terminal: `bento office island look view bay`.
- **Palms** join the trees you can pick.
- Towns you already have look as they did. To have the new look on one of the six you opened before, press **Just its look** beside it in **Towns**; what you built stays.

## 0.132.0 — 2026-12-26

**A castle town on a winter lake, a tour, and looks you can install**

- **Emberwick**: your office as a castle school at dusk. Spires, lit halls, snow, mountains and a sky with northern lights, seen from in front. Each department has a hall of its own. Press **Towns**, then **Wear it**; what you built stays.
- **Tour** walks you through your town: who is in each room, what they are working on, and what waits for you.
- **On a phone the town is clear to see.** Labels are hidden and the buttons sit behind one **⋯**. Tap a building to go in; a department waiting for your answer still shows. Snow and water move on phones too. **Hide labels** is on bigger screens as well.
- **Looks**: keep how your town looks and share it, or wear somebody else's from the registry, without changing what you built.

## 0.131.0 — 2026-12-26

**Build your own town, with your agents in it**

- **Six ready-made towns**: a harbour with teal roofs, a pink castle, a valley in blossom, a desert, a village in snow and a city on green canals. Press **Towns** beside Play and Edit and open one. Your people and departments move in, and you can put back the town you had.
- **Make it look like yours**: describe it ("a fishing village in our brand colours"), or pick the houses, the landmark, the trees and six colours, and watch the town change.
- **Keep a town under a name, save it as a file, and add one somebody sent you.** A file never holds your departments, your people or how your game was going.
- **Play and edit any of them**: an opened town is yours to build on.
- In a terminal: `bento office towns` and `bento office island look`.

*Fixed*

- **A paused connection says which site it is** when your agent's code names it, instead of only a number. When Bento can't match the address, the card says so and lists the sites the code names.

## 0.130.0 — 2026-12-26

**A mission you can walk into, and all of it from your phone**

*Missions*

- **A mission opens its room the moment it starts**, on your whole screen: its title on the wall, what it found out pinned up with where it was read, the plan with a stamp on each stage that's done, what it made on the table, the things you're counting in their rows, and a sealed letter when it needs you. It fills in while you watch, and you can answer it there.
- **Show me** opens it again, on a mission or a goal. Before there's a picture, or where nothing can draw one, the same wall is there in plain paper.

*Telegram and WhatsApp*

- **`/goals`, `/missions` and `/projects`** list yours. Tap one, or send its number: where it stands, what's next, and buttons for what you can do. Say what you want in the same line, `/missions 1 stop writing on Sundays`.
- **A mission's updates come with a picture of its room**, and a question comes with its letter and the answers as buttons. `/mute pictures` for words only.
- **A project's page as a picture**, and **Work on it here** to carry its chat on from your phone.
- The same three commands work in Chat, the prompt bar and `bento chat`.

*On top of Claude, Codex and Antigravity*

- **When one is out, everything carries on with the next**: missions, goals, a department's work and an app's AI, not only the chat. It goes back when the first can answer again, and tells you once.
- With two installed and no order chosen, Bento offers to set one up.

*Fixed*

- `bento channels whatsapp` stopped with an error instead of showing its settings.

## 0.129.0 — 2026-12-26

**Missions that drive, and GitHub in one press**

*Missions*

- **A mission does its homework first.** It looks into what it can find out, asks you only what's left, all together, then digs again with your answers. Before, it asked four questions seconds after you started it.
- **You see its plan.** Three to six stages, which one it's on, and what shows that stage is done. Under it: what it found out and what it made. The rest is under Look inside.
- **It goes straight on** while there's something useful to do, and after every three results it steps back and works a better way, with the reason. **Rethink it** makes it do that now.
- **When it gets there, it says what could come next.** One tap and the same mission goes on with everything it learned.
- **Out of today's AI, it asks to carry on.** It used to go quiet until tomorrow.
- **Every mission is one of your goals too**, and a scheduled mission knows what it did the time before.

*GitHub*

- **Connect GitHub is one button.** GitHub's own page opens, you say yes and choose the repositories. No token. It renews by itself.
- **Every change to a project is a version** you can look at and go back to, with what was asked for. On GitHub they go to a branch, and your main branch changes only when you merge.
- **Your files and what Bento remembers can be kept there too**, in a private repository of yours, and brought to another computer. Off until you choose it.
- GitHub saying no no longer stops a project from being made.

## 0.128.0 — 2026-12-26

**What Bento has to say reaches you on your phone, and you choose what goes where**

- **Everything your goals and missions have to say comes to Telegram and WhatsApp by itself**: a question, today's step, what Bento did, a goal or mission reached, a scheduled mission's result, and what failed. Before, only the questions of a mission that works by itself did. A scheduled mission told only the desktop.
- **Answer from there.** A button on Telegram, a number on WhatsApp, or your own words. Your agent knows what it just told you.
- **It doesn't nag.** Each thing once, never twice with your Brief, two hours of work in one message, and nothing that can wait at night.
- **Mute it**: all of it, until the morning, one kind, one phone, or one goal or mission. `/mute` on the phone, a button under each message, the bell on its page, Settings, or `bento channels news`.
- **The other notices come too**: a schedule's answer, a finished app or a long answer when you've left the page, what failed or was put on hold, a note from an agent or an app, a linked team's message, a machine that wants to join, an update. Before, most of these were a pop-up on the desktop and nothing else.
- **One table for all of it.** Settings → Channels → What Bento tells you has a row for each kind and a switch for each phone. Security and device alarms are always sent.
- **Every account has its own**, and whoever looks after an account can set it for them.

## 0.127.1 — 2026-12-26

**A new machine can't lose a database in its first second**

- On a brand new home, two things opening their databases at the same moment could each make the key, and whatever was locked with the one that lost couldn't be opened again. The key is made once now, whoever asks first.
- The tools that film the daily videos can have a narrator, with words that appear as they're said.

## 0.127.0 — 2026-12-26

**For somebody opening Bento for the first time**

Five kinds of newcomer sat at a fresh Bento with nothing but eyes and hands: a potter with a shop, somebody on a phone, a couple sharing one, somebody with no AI yet, and somebody who opened everything. This is what tripped them, fixed.

- **Type anything in setup and press Enter.** "What should I cook tonight?" is answered. It used to say "pick the one that fits". A goal goes straight to its plan.
- **Your goal is the first thing on your desktop.** The Town is one desktop along. If you chose a scene, it stays.
- **Reminders work the way you say them.** "Remind me tomorrow at 8" is one card and one time, and "make it 7:15" moves it. It tells you when your phone can't buzz yet, with the button that fixes it.
- **Forgot your password?** is on the sign-in page. Your recovery code lets you back in and you get a new one.
- **No AI yet?** Say what you want anyway. Bento keeps the question, helps you get a free AI, then answers it.
- **Families**: adding somebody says what a Member and an Admin can do, and tells you what to tell them. Changing your password asks for the new one twice. A Member isn't shown the computer's own controls.
- **Files finds your files**, by name and by what's in them. "Invoice" used to find only Bento's manual.
- **An answer you asked for from the desktop stays.** It was gone after 45 seconds.
- **The app wall is shorter and readable.** Icons sit in the middle of their tiles, and the twelve tools for looking after the computer are one folded line, Under the hood.
- **Windows use the height of the screen**, and nothing covers their right edge any more.
- **What a build costs is added up and counted in Token Analytics.** It showed only the last part, and the total was never counted.
- **No alarms on day one.** Bento's own nightly check waits until you've been here a couple of days, and it isn't shown as your agents' work.
- Pressing Deny reads "you said no". It used to be a red failure with instructions meant for the AI.
- The installer and `bento setup` say what each step is for, in plain words. A fresh Linux computer gets the sandbox it needs.
- **The AI Bento recommends in setup is the first choice you read.** On a phone it was the last of four, with its button off the screen.
- On a phone: search in Settings finds the right card, the chat list closes when you tap beside it, and nothing sits on top of the buttons.
- Play the Town and leave without building, and your Town is as it was.

## 0.126.0 — 2026-12-26

**The ordinary jobs, done better and with less asking**

We wrote down [what success means for Bento](docs/design/success.md), gave twelve ordinary jobs to Bento and to Claude Code by itself, and fixed what Bento lost on.

- **"My Downloads folder is a mess"** is one card with the whole sort on it. Nothing is deleted or overwritten, and "undo" puts it all back.
- **"What did I ask you for, and what is still open?"** is answered from your own chats.
- **"Every weekday at 8…"** is set up without a card that repeats your own words. A chat set to Ask still asks.
- **An invoice in rupees with GST is a tax invoice**, and what only you know is marked for you to fill.
- **What was made is right under the answer**, with its first page showing. It was below the time and the buttons, often off the screen.
- **The first app after setup is in use in about two and a half minutes.** It was over seven, on a busier computer. It asks for what it needs as it opens, and so does any app you ask for in a chat.
- **Small jobs stay with your agent when a company is open.** Work that a department does still goes to them.
- **While it works, it says so in words**: "Looking at your apps", where it said "app_list".
- **Phone windows are solid in every theme.** In the glass themes one window's text showed through the next. The main button is readable in all fifteen.
- Devices opens with how your machines are in one line. Chat opens taller, and a chat is named with whole words.

## 0.125.0 — 2026-12-25

**Goals that help, and questions that make sense**

- **A goal's page is about one thing**: what it needs from you next. Bento does its part before it asks. For a name, it brings four and says which it would take. Once you choose, the text to paste and the link to open are ready.
- **Say what you want, and Bento finds the ways.** "I want to grow my money" gets a few questions with a suggested answer each, then real ways with what each takes, could bring and risks. When the finish is out of reach, it says so.
- **It judges who should do it**: your company can, it can with one more person, or it needs a company of its own. You can insist.
- **The Goals scene tells you its thought**: why it's drawn that way, what one thing stands for, what changes next. Say how you'd rather see it. Questions are answered right there.
- **An approval card says whose work it is.** It names the company, the mission, the goal and the step. If you have another company open, open that one from the card or answer and stay.
- **Python is explained in plain words** on the card: what it's for, the files, sites and programs it names. The code is folded underneath.
- A hand-over that failed says so in the chat, and your agent does the work itself. It used to read "done".
- A mission's step that didn't work says why.
- The ledger no longer says "ok" for code that was sent back and never ran.
- `bento goals today` shows what's ready, and `bento goals pick` takes one of the choices.

## 0.124.0 — 2026-12-25

**Changing company changes the desktop**

- **Each company has its own look.** Its scenes and its theme come back as you left them. The first time you open one, it gets a look none of your others has, and you can keep the one you had.
- **You see it happen.** Your desktop shrinks into a bento box, turns into the other company's beside the people who run it, and grows back to fill the screen. Click or press Esc to skip.
- **When the chat changes it, it says so**: "Loading Clay Room…", and "from Telegram" when it was your phone. Opening another space says which one is loading.
- **The windows follow too.** Missions, Goals and Projects show the company you're in, with All companies one press away. A page about another company goes back to its list, and anything waiting for you elsewhere is still named.
- **A goal's chat stays where you scrolled it.** It used to jump to the top each time the page redrew, and stopped following new messages.
- Buttons are readable in the Field, Claymorphism and Bento (grid) themes.

## 0.123.0 — 2026-12-25

**Missions that say what they're doing, and stop asking about every calculation**

- **The top of a mission's page says it in a few words**: Working, Waiting for your yes, It has a question for you, Asleep until 14:20. What it needs from you is right there, with the buttons.
- **Every step is listed as it happens**: who, what, on what, what came back and how long it took.
- **You can see what it thinks.** Each time it looked: what it saw, what it weighed up and why it left the others, what it expected and what happened. Its research with links, its records and files, what it knows, and everything it ran have a tab each.
- **Ask it anything**, on its page, in Chat, on Telegram or WhatsApp, in a terminal, or from another AI app you connected. It answers from its own record.
- **What it asks you comes to your phone**, with the answers as buttons on Telegram.
- **It works without asking, inside its limits.** One yes covers a mission's calculations, on Claude Code, Codex, Antigravity or Bento's own agent. In a test with seven steps it was a question for each calculation before, and none after. Messages, posts and orders still ask.
- **Scripts are kept as files.** An agent that will run the same code again saves it with a name, a heading and inputs. Your yes covers that script, for any of your agents, until its text changes. They're in Files, and `bento scripts` lists them.
- The main button on an approval card is readable in the light theme.

## 0.122.0 — 2026-12-25

**Every screen opens with the thing it's about**

- **Missions** opens with how things stand and a picture: the goal it works on, or the people on it, a room for each mission. A mission's own page shows its team.
- **Projects** opens on the page being built, or on its team until there is one. Connecting GitHub is one line until you ask for it.
- **Your company is a box you look into.** Companies shows each department as a compartment with its people in it, what they're working on now and what waits for you. The Office's Company panel, making a company and the ready-made ones have the same look.
- **Chat is quieter.** Which AI answers, its model and how much it may do sit with the message box. Everything else is behind ⋯. A new chat greets you with today's step.
- **Apps show their own picture.** In App Studio, the Store and the registry, an app is a photograph of itself. Bento takes it while the app can only read, never act. The five small starter apps were redrawn, because on a light theme you couldn't read them.
- **Files** shows what's inside what was made lately. **Gallery** is a wall of the things themselves.
- **Three fewer apps to look through.** MCP Servers and Skills are the Store's **Connectors** and **Skills** tabs. Model Manager is **Settings → AI providers → This computer**. The old names still find them.
- **Services you sign in to** (a broker, Canva, Notion and more) are now listed in the Store with a Sign in button.
- **Themes** shows each one as a small desktop in its own colours.
- **Permissions, Oversight, Logs, Profile, Token Analytics, the Timeline and Docs** were redrawn in the same look, and Settings is set in the same type.
- A connector whose program isn't on this computer says so in words.
- The old name, AgentOS, is gone from the screens.

## 0.121.1 — 2026-12-25

**A video a day**

- A filming rig for the daily videos (`packaging/dev/reel/daily`). It films the real Town on a throwaway Bento, frame by frame, so a machine with no graphics card gets a smooth 1080x1920 video with captions and music. Nothing in Bento itself changed.
- A second film, `bored.py`: somebody bored asks for a game, Bento saves it as an app, and it's played to the final boss. The game is `games/get-to-yes.html`.

## 0.121.0 — 2026-12-25

**What you're after, as a box you can look into**

- **A new scene: Goals.** A lacquer bento box on your desktop with a compartment for each goal and mission. What lies in it is your count: stepping stones for a half marathon, parcels for customers, coins for money saved. Letters are what waits for you. The Town still shows your agents at work.
- **Press a compartment and you go inside**: how far you are, today's step with its buttons, what Bento needs to know, and what comes next.
- **You choose what stands for a goal**, from nine things. Until you do, Bento picks from your words.
- **The same picture opens the pages.** A goal, a mission and your Brief now start with the one thing to know in large type, beside their picture. Goals in the list have theirs too, and it's the first thing on your phone's Home.
- **It works on every machine.** Drawn live with a graphics card, as finished pictures without one, in plain colours on a very small one. The counts are the same. There's a lamplit version for the evening.
- Titles across the apps are set in a warmer, larger type.
- Once you keep a goal, your second desktop shows the box until you give it another scene. `bento goals box` prints it in a terminal.

## 0.120.0 — 2026-12-25

**Would you like to see it?**

- **BIG answers.** Bento answers in words, then offers to show you. Say yes and it makes a picture you can move round in, for that one question: a roll of lampredotto on a counter above the real Florence, Everest standing in the deepest trench in the sea, sunrise over a valley on the Moon. There's no template. The AI decides what it should be and draws it.
- **What's real comes first.** Real maps, photographs and scanned objects are used wherever they exist, and the picture says what was drawn.
- **It looks at its own work.** It photographs each try, sees what's weak and puts it right, at least three times. Bento checks every number on it against its source, and won't finish a picture with one it can't trace.
- **Ready fills your screen.** Drag to look round, press a label to see what's known about it and where that came from, ask the next question, or open the chat beside it. While it's being made you can look at it so far, or do something else.
- **Works on anything.** A machine without a graphics card gets the finished pictures. A phone gets its own framing.
- **A mission as a picture.** See it BIG on a mission shows where it stands, from its own numbers.
- What the AI draws runs in a locked box: no internet, no files, no sign-ins, nothing of Bento's.
- `bento stage pictures` tells them in words. Switch the offers off with Answer BIG.

## 0.119.0 — 2026-12-24

**A mission that asks first, and agrees with you on how**

- **A big goal with no word on how is narrowed down before anybody works on it.** "Turn 200 dollars into 1,000" can go very different ways. Bento reads what your company, your goal and its memory already say, and asks only what's missing: how much you can lose, by when, which account. Up to four questions, with answers to tap, in chat or on the mission's page. Leave one empty and Bento chooses, and says what it chose.
- **It asks back in chat.** The questions come with the answer to the message that started it, and you can answer there in your own words.
- **Its people argue over the way.** Once it has studied, up to three of them each propose a way from what was found, then say what's weakest in the others'.
- **One brief to say yes to.** How it would go about it and what else it weighed, who does what, the new agents and tools it needs, what it writes down as it goes, the rules it holds itself to, when it stops, and how likely it is to work. Nothing new is made before your yes. Say no and it works with what's here, or write to it and it thinks again.
- **It keeps its own records.** The tables in the brief are the mission's own, and each step reads them before it decides.
- **Your yes can cover its calculations.** On a machine with a sandbox, an agreed mission runs its tests and sums sealed, with no network, without asking each time. It ends with the mission.
- A mission can ask you one thing later on too, with answers to tap. Its agents now call the tool for an order or a message themselves, so the exact step is kept for your yes. One had only asked in words, and a yes to that sent nothing.
- A mission no longer says there are no agents when all of yours work in a company. The company you have open does it.
- Something you answer on one screen leaves the count on your other screens at once.

## 0.118.0 — 2026-12-24

**Missions that act inside limits you set**

- **Allow this kind.** On anything a mission kept for your yes, say yes to more like it: what must stay the same, what may differ, which part says what it costs, and your limits for one, a day, in all and how many a day. After that a step like it goes out by itself while it fits. Anything else still asks, and says why.
- **Bento keeps the limits, not the AI.** They're checked just before each one goes. A cost it can't read always asks. Email, switches and anything that needs typed words always ask too.
- **It practises on paper first.** A mission that could spend or trade writes its orders down and sends nothing, until you say to use real money. Practice results are never mixed with real ones.
- **A stop on your balance.** Pick a number it has read from a connected service and where spending stops. Bento reads it again before each order, and at the stop it takes every money yes back.
- **Tick the connected services it may use.** Its agents can look things up there by themselves. Changing something still asks.
- **It wakes when something happens:** a number crossing a line, a file or a page changing, another mission finishing, or a mail from somebody. Watching uses no AI.
- **One step can't use up the day.** Past about a third of the day's AI, whoever is working is told to finish with what they have.
- A mission can save notes in its own folder after reading a web page. It used to wait for your yes each time.
- `bento mission allow`, `disallow`, `paper`, `real` and `stop-at` do it in a terminal, and `--service` picks what it may use.

## 0.117.0 — 2026-12-24

**Missions that study first, and that you can steer**

- **It studies before it acts.** A mission reads what Bento already has, the plan of a goal you keep included, writes up to six questions, looks some up on the web and has your agents find the rest. What it found and what it couldn't is on its page, and kept as one paper.
- **It starts from your goal.** A goal whose plan is mostly Bento's work has one Start button on its page. The mission is made from that plan, ticks its steps as they're really done, hears when you do yours, and shares one finish and one number with the goal. What waits for your yes is on the goal's page too. A mission already working on the same thing can be tied to it, and `bento goals start` and `tie` do it in a terminal. A goal used to be paused when a mission took it over.
- **It doesn't sleep because a market is shut.** Studying, planning and judging go on at any hour. Only a step that needs the place open waits for it.
- **You see the loop.** Goal, Measure, Limits, Prepare, What's next, Act, Sleep and Look back, with the part it's at lit. Press one to see what it did there.
- **Watch it work.** Who is on what, with which tool, and what came back. When it sleeps, what will wake it.
- **Write to it at any time.** Whoever is working reads it while they work.
- **Correct what it believes.** Say it's right, not true, or put it better, or add something it should know. Yours wins.
- **Choose its next step**, do it now, drop it, or stop the one being done.
- **Change its direction in your words.** It says back what stops, what starts and what comes next, and changes nothing until you say yes. Every way it has worked is kept, and you can go back to one.
- **Say how often it asks you:** before every step, when it wants to change direction, or never. What leaves your computer always asks.
- `bento mission redirect`, `next`, `skip`, `knows`, `right`, `wrong`, `reword`, `forget`, `back` and `confirms` do the same in a terminal, and your agent can pass on what you say in chat.
- A mission asked for in chat starts at once, no longer at the next minute.
- A mission's orchestrator that misnames a tool's argument is told so and tries again. It used to end the whole run.
- **An account's database can't jam any more.** Two parts of Bento asking the same new question of it at the same moment could break its list of prepared queries, and nearly everything on that account then failed until a restart.
- An answer you give a mission while a step is running reaches whoever is working on it, and its live list puts each answer on the right step and says when one waits for your yes.
- A mission's questions come one at a time, so what it did, does and does next stay in sight. When the goal looks out of reach, it says so once.
- Quitting the terminal app while it waits for the server no longer ends on an error.

## 0.116.0 — 2026-12-24

**Missions that work on a goal by themselves**

- **Give a mission a goal.** Say what you want to reach. Bento works out how to count it, gets ready, picks a step, writes down what it expects, has your agents do it, sees what came of it, sleeps, and wakes to pick the next. It goes on until it's there or you stop it.
- **It's offered when it fits.** In chat, on Home and in the Company panel when a company says what it's for and nothing works on that, and on a goal you already keep.
- **Nothing goes out without your yes.** An email, a post, a message or a change in a connected service is kept exactly as written. Read it, say yes, and that exact thing is done once. It's on your Brief and your phone too.
- **One page that says how it stands.** The number against what was expected, what it did, is doing and does next, what it believes and how sure it is, and every decision with why.
- **What each step makes is kept** as a file in your workspace. Read it from the mission's page, on a phone too.
- **Limits only you can change:** how often it looks, posts and messages a day, and how much AI it may use.
- **It survives a restart.** Work that was cut off isn't repeated, and something that may have been sent is asked about, never sent again.
- `bento mission` does all of it in a terminal.
- A mission that may write in a folder now gives its people the tool to. Before, only somebody who already had it could save there.

## 0.115.0 — 2026-12-24

**Play the Town**

- **Play.** The Town has a game in it now. Start from a tent and four people by the water, send them for food, wood, stone and gold, and build houses, farms, a market, towers and walls. A camp becomes a village, a town and a city, with more land each time. Raiders land now and then, traders and travellers call, and you can turn raids off.
- **Whatever you leave is the Town.** Press Done and the place you built stands on your desktop from then on, with its windows lit at night. Put it back undoes the whole visit. The game saves itself as you go.
- **Edit.** The same pieces, free. Place, drag, turn, copy and remove them, lay paths, raise land, dig a pond, clear trees, and drag a whole department somewhere else. Undo goes back forty steps.
- **On a phone, a laptop or in the Office window**, in all five settings, with each company keeping a town of its own.
- **Agents with nothing to do take a stroll.** In the regular Town they come out by their own houses, with "off duty" on their name. The moment work arrives they run in and are at their desk.
- `bento office town` says what stands, and `bento office town undo` puts the last one back.

## 0.114.0 — 2026-12-23

**Home**

- **One home.** Under the ask box you see what waits for you, today's step, what Bento is working on, what it just finished, and one next thing. The phone shows the same, and `bento home` prints it.
- **Six apps in front.** A new desktop's dock holds Chat, Goals, Projects, Missions, App Studio and Files. The rest are in the app wall. A dock you arranged is left as it is.
- **What's next, with a plan ready.** When something is finished Bento works out the next thing that would matter, with its steps. Start sends it as your message; Not now and Never put it away. Settings, Agents, Plans ahead turns off the part that uses your AI. `bento next` in a terminal.

**The first five minutes**

- **Setup is three questions:** who you are, what it should think with, what you came for. It took 10 screens before. Everything it no longer asks is offered on Home when it would help.
- **The thing you asked for is being made when you reach the desktop**, and opens by itself. Its permissions are asked right there.

**Watching work**

- **A plan you can see.** Anything that takes a while shows its parts, the one being made now, and what it looks like so far. It no longer draws a blueprint of something it is busy making.
- **An app opens minutes into its build.** You use the first version while the rest is added. If you change it meanwhile, your version is kept.
- **No more fifteen-minute stop.** A build ends when it has gone quiet, never because it took long.

**The Town**

- **Real surfaces.** Tiled roofs, stone, plaster, grass and laid paving, trees with leaves, rocks, fields and a market. Shadows cross the ground with the sun, and the sea has depth, waves on the shore and light on the bottom.
- **Weather.** Clear, cloudy, mist, rain or snow, beside the time of day, or let it follow the day.
- **Smoke rises from a district while somebody in it is at work**, and the engine steams while it carries work.
- Screens without a graphics card keep the simpler drawing and cost what they did.

**Pop-ups**

- **One column, measured, nothing on top of anything.** At most three at a time, the same message counts up, and each stays as long as it takes to read. A question stays until it's answered and tucks away if you leave it.
- Bento no longer opens its news over your desktop, or tells you about a background download you never asked for.

**Your phone**

- **Bento can reach your lock screen.** Turn on notifications under More on a phone, or Settings, Channels, Notifications. You hear when a step needs your yes, when your Brief or a goal has something for you, when long work finished, and about security. Nothing is sent while a Bento page is in front of you.
- **It shows who asks, not the details.** A notice never carries the command, a title or what an agent wrote. Tap it and the page opens at the right place. Each one is encrypted for that one browser.
- **You choose per device.** Tick what each phone or browser hears about, send a test, or remove it. `bento notify` does the same from a terminal.
- **It says what's in the way.** Notifications need an https address, and on an iPhone Bento has to be on the Home Screen first. The card tells you which one is missing.

**Settings and Chat**

- Settings is three short groups: Your agents, Connections, This computer. Fields and buttons match the rest of Bento.
- Chat's list shows the kinds of chat you have; the others are under More.

**Fixed**

- The first account now takes the page with it. What you did in the minute after making it was filed under no account.
- An approval on Home says what it is for, not the tool's name.
- **A new machine no longer says its ledger was tampered with.** Making the first account moved the ledger into the account and left its key and marker behind, so Bento reported deleted rows minutes after setup. They move together now. A machine already showing that alarm is put right at its next start, only when the missing rows are found, intact, in the account.
- "Secrets isn't working" is no longer said about secrets that are sealed with your password, which is how they should be.
- A finished app asks for new permissions when you open it, not on top of whatever you're doing.

## 0.113.0 — 2026-12-23

- **Goals, projects, missions, apps and chat know each other.** A goal's page shows the projects, apps, missions and schedules made for it. A project's page shows its goal and everything made for it, and a mission and an app say which project they're for. Before, a morning check made in a project's chat was nowhere on that project.
- **Start a project from chat.** "Set it up as a project" shows you the plan on a card: the team, the folder, the goal it's for. Say yes and the same chat carries on as the project's chat. Your agent used to say it couldn't, and built a loose folder.
- **What you ask for in a project's chat hears its brief.** A mission or a schedule set up there runs in the project's space. A schedule used to run knowing nothing about it.
- **Every part of Bento has its tools.** Goals, projects, companies, missions, agents and apps can each be read, made and changed by your agent, whichever AI it runs on. Making a project, changing an agent and turning a mission on ask you first, on a card that shows all of it.
- **Use Bento from another AI app.** Settings, Permissions, Other AI apps makes a key for Claude Desktop, Claude Code, Cursor and others. The app reaches the parts you tick and nothing else, and asks you before each change. `bento mcp key` does it from a terminal.
- **Small apps are built in one go.** Your agent makes a tracker or a list itself instead of handing it to a department. Measured with Claude Code: 43 seconds and one card, where it was 323 seconds and 14 cards.
- **Fewer cards on a project.** A one-line change to its page took 13 cards and now takes 2. Its team writes in the project's own folder without asking (unless you choose Everything asks), a department you gave work to hands it to its own people, and looking up where a project stands no longer counts as reading outside content. Commands, hidden files and anything outside the folder still ask.
- **Small fixes.** "Invalid Date" on a goal's page is gone, and 3 of 10 customers shows as 30%. A card nobody answered is written down as not done. Git says why it can't run when the sandbox is on and missing.

## 0.112.0 — 2026-12-22

- **The rest of Bento has the new look.** The Store, the Brief, App Studio's start page, Settings and Chat now look like Projects and Missions: calm cards, one filled button on a page, tabs that read as tabs, and labels in ordinary words instead of small capitals.
- **The Store is five tabs instead of seven.** Browse opens first and is the Bento Registry. Connectors has the services Bento knows and one search over everything published. Skills, Starter apps and Add your own are the rest. Building with AI is App Studio's own start page.
- **The Brief is easier to act on.** Each item is a card with what it says and its answers as buttons. Its times are changed in one small sheet, and on a phone the item you just answered stays in front of you.
- **Suggested and How I'm doing** are drawn the same way, with Why, what a yes would do, and three answers on each card.
- **Permission screens are in plain words.** An app asks to "read its own data" or "use your AI", with what it's for underneath. The technical name shows when you point at it.
- **Settings is quieter.** One readable column, plain icons, and a card no longer repeats the name of the tab it's under.
- **Buttons on a phone are 44 pixels tall everywhere.** About forty in Settings, Chat, the Store and App Studio were smaller. The ⓘ is a small mark again, and just as easy to hit.
- **App Studio's code is on paper**, not grey, and an app's assistant button follows your theme.
- **Small fixes.** An empty chat says how to choose an AI above its suggestions, and a browser that couldn't be downloaded says which address couldn't be reached. "AgentOS" is gone from forty more sentences on screen.

## 0.111.0 — 2026-12-22

- **Bento makes documents, decks and spreadsheets itself.** Ask for a proposal, a pitch, an invoice or a budget and you get a finished Word, PowerPoint, Excel or PDF file, laid out in one of seven looks or in your own brand colour. The agent used to write a script for each one, and on a machine without the right library there was no file at all. A Word proposal took 163 seconds before and 49 now; an invoice takes 10.
- **You see the pages before you open anything.** The first pages are under the answer. Open shows all of them, on a phone too, and Ask for a change starts the message for you.
- **The sums are Bento's.** An invoice's totals and every formula in a spreadsheet are worked out and checked when the file is made. A formula that can't work is named to the agent, so it's fixed before you see it.
- **What nobody told it is marked.** Your phone number or a bank account you never gave is a highlighted blank in the file and a line in the reply, never a made-up one.
- **Flyers, posters, menus and invitations.** One designed page, on paper of the exact size, as a PDF to print and a picture to send. Bento checks that every word is on the page.
- **A story saved from the Stage is a real deck.** Numbers, charts, tables, steps, timelines and maps are slides you can edit, under a proper title. They used to be pictures of dark phone cards, with your whole request as the title.
- **The answer comes first.** What the agent said while it worked is folded above its reply in Chat, and a phone gets only the reply.
- **A change starts from the last version.** Bento keeps what each file was made from. It replaces its own version and never writes over a file you have changed.
- **`bento make`** in a terminal: a document from a markdown file, a deck or a sheet from JSON, with the server down.

## 0.110.0 — 2026-12-22

- **Goals: say what you want to reach, and Bento gets you there a step at a time.** Tell it in Chat or in the new Goals app. It works out a plan with dates, does its own part, and brings you the next step on the day: on the desktop, at the top of your phone's Home, in your Brief and in an empty chat. One tap records it.
- **Your lead agent decides who works on a goal.** It picks the company that fits and gives each of Bento's steps to the right department or agent. You can change it.
- **A goal is looked after.** Once a week, and sooner when steps slip, a checkpoint isn't reached or you answer a question, Bento looks at the plan and changes what no longer fits. Your goal, its finish and its date stay yours.
- **Questions wait for you.** What Bento needs to know stays on the goal, Home and the Brief until you answer.
- **Home and an empty chat ask what you want to get done**, with openers about your goals and things worth asking for, in place of checking the CPU and the disk.
- **Setup asks what you want to get done.** Say it in a sentence, and the next step is the one that does it: a goal with a plan, a project, a small app, or just a look around. `bento setup` asks the same.
- **A department given a step you agreed to starts by itself.** Handing it to its own people no longer waits for a second yes from a screen nobody is at. What those people then do is asked about as always.
- **`bento goals`** in a terminal: plan, add, done, move, answer, progress, with the server down.
- **Long hand-overs finish on newer Claude Code.** It moves a tool call that runs past two minutes to the background and ends its turn, so a department could come back saying nothing was finished yet. Bento's runs now wait for the work.

## 0.109.0 — 2026-12-22

- **Missions has the new look.** Every part of it is built from Bento's design kit, as Projects is: your missions as cards with how the last run went and when the next one is, one clear button on each page, and full-size controls on a phone. It holds in light and dark.
- **Four tabs instead of five.** Missions, Flows, History and Shortcuts. Edit is gone: it listed the same missions a second time. Editing, running with something to work on, the web address that starts a mission, and deleting are on the mission's own page.
- **Tap any part of a mission to read about it**, beside the flow on a wide window and over the page on a phone. Permissions sit with the agent that holds them, each with its switch and what it was used for.
- **A flow has a page of its own**: its steps, adding one, letting the AI draft them, the passwords your vault types, and which missions play it.
- **What you're typing is kept.** The page redraws when something changes, and a half-typed site or answer used to be lost when it did.
- **Agents are managed in one place.** Try it, Share and Delete are on each agent's card in Settings → Agents.

## 0.108.0 — 2026-12-20

- **A project's team is yours to shape.** In the wizard, leave anyone out and add someone: a role from any kind of project, a role you describe in a sentence, or one of your own agents. On the project page the Team tab adds and takes people off the same way.
- **A project can be edited and deleted.** Edit changes its name on screen, goal, who it's for and notes. Delete asks what goes with it (the people made for it and its company, its folder, what it knows); a GitHub repository is never touched.
- **Talk to a project on its own page.** Its chat sits beside every tab on a wide window, and is the first tab on a narrow one. It's the same conversation as Chat's.
- **Connecting GitHub is a wizard.** Choose Sign in with GitHub or a token, follow the steps written out for GitHub's page, and you're connected. An admin is walked through registering the machine's GitHub app. Then one tap gives your agents GitHub's own tools through its MCP server.
- **The knowledge graph is rebuilt.** Search finds a name or a relation and shows what it joins, tap a thing to see its facts and take a wrong one back, a list view, and your companies and projects drawn beside it if you want. A project's Knowledge tab draws its own graph. `bento kg` from a terminal.
- **The graph fills.** Fill from memory reads what is remembered into the graph (and the maintenance loop does it every half hour). A chat that read a web page or ran a command now still learns from your own words; before, such a chat never learned again.
- **Agents hear the facts about what they're asked.** Each turn got the twelve oldest facts in the graph; now it gets the ones that name something in your message, then the newest.
- **A browser sign-in in chat says where to go.** The chat shows the sign-in with Open the browser, the browser comes to the front, and the notice stays until you act. Claude Code's usage warning no longer reads as "rate limited".
- **MCP keys are really in the vault.** A server's keys and Authorization headers were left in clear in config; they move into the vault on the next start.

## 0.107.0 — 2026-12-19

- **A new project is a wizard.** Tap a kind and it asks one thing at a time: the name and goal, who works on it, where its files live (you can connect GitHub right there), and what may go ahead on its own. Then it opens in Chat.
- **The team asks before it builds.** A project's chat opens with a few questions for its kind: the brand and its feel, the sections, what a visitor should do, and whether you have pictures or want them made (Higgsfield is offered for every kind that makes a page). Say "go ahead" to skip them.
- **Chat has a Projects tab.** Each project's chats are under it, with Open for the project page and ＋ for another chat. Chat about it on a project opens the same chat.
- **A project's page shows with its styles on every machine.** On a machine with accounts or from another device the preview lost its stylesheet; it is now served through a short-lived ticket.

## 0.106.0 — 2026-12-19

- **Projects: say what you want to build, and Bento sets up the team, the repository and the tools.** Pick a kind (SaaS web app, landing page, mobile app, API, influencer and social, ad campaign, or your own idea), give it a name and a goal, and choose whether it gets a company of its own or joins one you have. A project keeps its own brief, knowledge and memory, which every agent working on it hears, and a git repository on this computer or on GitHub.
- **A SaaS project is three tiers**: a React front end for Netlify, an API service for Render (with its render.yaml), and Supabase for data and sign-in.
- **Extensions are MCP servers your agents use.** Supabase, Netlify, Render, Canva, Meta Ads and the rest are set up as extensions with your own account, and the project's agents get their tools. Reads run; anything that deploys, posts or spends asks you. The Extensions tab says which are connected.
- **The built site shows inside the project**, and Chat about it opens a chat that knows the project. Changes land on a branch with a pull request; main changes when you merge.
- **Setup asks what you want to build**, so a first project can be started from the wizard or `bento setup`.
- Your GitHub sign-in is kept in your own vault; the machine's GitHub app id in the machine's. `bento project` does all of it from a terminal.
- **A new look, and the rules behind it.** Bento has design guidelines now (docs/design/guidelines.md) and a small set of components built from them: headers, tabs, cards, lists, fields, chips, stats and empty states. Projects is the first app built only from them, so it reads the same on every theme, light or dark, and on a phone. Missions, the Registry, App Studio, Chat and Settings move to them next.
- **Missions can follow a repository**: start on a push to main, a pull request or a release, checked every 90 seconds or so.

## 0.105.0 — 2026-12-19

- **Flows have a tab of their own.** Missions now reads Missions · Flows · History · Edit · Shortcuts. Before, flows sat at the bottom of the list of missions. Each flow says which missions play it, and a tap opens that mission.
- **Names in a mission open what they name.** In the Mission Studio an agent's name opens its editor, an app's opens the app, a flow's opens it with its steps, and a mission's opens that mission.
- **A switched-off mission says so.** It holds none of its permissions, so an app it lists was refused with "add it to the apps it may call". Now the refusal says it is switched off, and Run now offers to turn it on first.

## 0.104.0 — 2026-12-19

- **A mission can start another mission or a department.** In the Mission Studio, Executor → Add to it → Missions and departments it may start. Each one runs as its own mission and its answer comes back; a department's head leads it and its bosses sign it off. Before, a mission given `run_flow` as its own tool was refused every time.
- A chain that would loop (A starts B, B starts A) is refused, and missions start each other four deep at most.
- `bento flow add NAME --may-start sales-desk` does the same from a terminal, and `bento job show` says what a mission may start.

## 0.103.0 — 2026-12-19

- **An answer ends with what it made.** When a chat turn makes an app, a mission or a file, a card for each sits under the answer with Open. An app that needs permissions has Approve what it uses, which opens its permission screen; a mission, saved switched off, has Review and turn on, which shows what it would be allowed and switches it on. The cards stay when you come back, and never ask again for what you already approved.
## 0.102.0 — 2026-12-19

- **A mission opens like an app in App Studio.** Open on a mission shows your missions down the side, a few sentences on what the whole mission does, and three tabs. What it does draws it part by part: when it starts, what it is told, the orchestrator, each agent on its team, what it uses itself and where its result goes. Executor lists every permission grouped by who holds it, with what it was used for and a switch. Runs lists what it did. Tap any part to see it on the right; with nothing picked you see the last run step by step.
- **Plainer permission words.** "fetch pages from example.com/pricing" instead of a raw rule, for a mission's permissions and for the steps it was refused.
- `bento job show NAME` starts with the same few sentences.

## 0.101.1 — 2026-12-19

- **Web search works in chat on Claude Code.** Bento gave Claude Code its search tool and never allowed it, so every search was refused and the answer came from memory. It is allowed now whenever the search tool is ticked.
- **"Every weekday" is one schedule.** A new repeat, Monday to Friday at a time, in the chat and in Missions → Schedule. Before, the agent made five weekly schedules and you answered five cards.
- **No more empty folders in your workspace.** Every chat turn on an agent app left a folder under builds/ for an app it might build, built or not. A turn that builds nothing now leaves nothing.

## 0.101.0 — 2026-12-19

- **Edit, Try again and Copy on every message.** Point at a message for its buttons. Edit changes your question where it is; Try again asks it again, and ▾ tries again on another brain for that one answer. Nothing is lost: ‹ 2/2 › under the question switches between the versions. ↑ in an empty box edits your last message. Code blocks have their own Copy.
- **Attach any file.** ＋ → Photos and files, or drop them on the box. Pictures are seen; other files are saved in your workspace and the brain is told where, so it can open them.
- **Connect a tool from the chat, best first.** ＋ → Connect a tool, or `/connect github`, lists connectors in the order your agent ranks them: connected here, set up here, checked by Bento, the service's own, others', programs, GitHub. What you've used lately comes first in each group, and each row says why it's there. `bento mcp find` prints the same list.
- **Commands.** Type `/` for them: connect, files, retry, edit, new, clear, mode, story, huddle, mission, phone, export, help.
- **What an answer used.** One line under an answer: steps, pages read, who it asked, how long. Open it for the sources.
- **A file beside the chat.** Open on a file an answer made shows it next to the conversation when there's room.
- **A quieter header.** Phone, JSON and Clear session sit behind ⋯ on every screen.

## 0.100.99 — 2026-12-18

- **A company has principles.** Write them in Settings → Companies, one a line. Every agent working for the company hears them right after its soul (your agent on any brain, each mission's orchestrator and the people in its departments), and the bosses and the auditor check finished work against them. They never give anyone more permissions. `bento company edit --principles` sets them from a terminal.
- **When nobody in the company fits, you choose.** Your agent lays out the choices: add a person to this company (in a department or a new one), open another company, start a new one, or do it this once. Adding a person is asked on a card that shows who, where and with which tools, and a tool a company person can't have is left out and named.
- **A mission's executor reads like an app's.** Missions → Details → Its executor lists each permission in words with a switch and what it was used for in the last 30 days, and what it was refused. Its sites, recordings, its own tools and a run limit are added there, so a recording can be added to a mission you already made. The Edit form stays short.
- **Sign in with Google in a normal window.** Google refuses to sign in to the Web window, because Bento drives it and says so. Settings → Accounts → Websites, and the Web window when Google refuses, now offer a normal window on this computer with the same browser and sign-ins and nothing driving it. Sign in, close it, and your missions use that sign-in. `bento sites signin suno.com --window`.
- **Replaying a recording no longer asks you to type a confirmation.** Each step was flagged as going to a site "you never named". A recording's steps are approved when you record or keep them, so a replay isn't asked again. Posting and paying still ask.

## 0.100.98 — 2026-12-18

- **Setup starts with your account.** Every new setup begins with Make your account, for one agent as well as for a company, and the first account is always an admin. It can't be skipped, and Finish later only appears once it's made. `bento setup` starts there too.
- **Older machines are asked for an account once they update.** A machine that finished setup without one opens setup on the account step alone, `bento update` asks for it in the terminal, and `bento serve` says so when it starts. A machine set up from a hub, or a Zero, is never asked.
- **The account step reads plainly.** It says what changes when you make it, in three short lines.
- **A free Groq or Gemini key understands speech.** Settings → Voice → Listening and the setup step offer one key box, with Groq and Gemini first. The key is checked, saved under AI providers, and your brain stays as it is. `bento setup` offers it too. When an agent app like Claude Code is the brain and nothing can hear, Bento says it can't.
- **Voice mode says why it isn't listening.** When the browser's speech recogniser was blocked or switched off, voice mode sat on "listening…" and heard nothing. Now it stops and says what's wrong and how to fix it, and this machine's own hearing (a free Groq or Gemini key, whisper.cpp or a voice key) takes over when the browser's can't. A sound wave shows how loud you are while it listens.
- **Missions has two views.** Your missions is the list; ＋ New mission opens describing your own and the ready-made ones. Nothing for making a mission sits under the list any more.
- **The Plain scene.** Your wallpaper, the search bar and the widgets you pin. Right-click → Add a widget pins one of your apps on any scene.
- **A `find` that only lists files no longer asks for typed confirmation.** The ethics reader counted any `find` on a line it couldn't read exactly as a hidden delete. Now only one with `-delete` or `-exec rm` counts.
- **Text boxes look lighter in the light theme.** Fields in Settings had a dark outline and the dropdowns had lost their arrow. They now have a soft line and a warm fill, the arrow is back, and the box you're typing in is outlined in the accent.

## 0.100.97 — 2026-12-17

- **The AI drafts a flow's steps, and your agent does the web parts.** Under a flow's steps, ✦ Draft the steps with AI proposes steps from your words, and you add the ones you want. A part in a web page goes to your agent, which does it in the Web window, stops for you to sign in, and adds what it did to the flow on a card. Your sign-in isn't kept.
- **Codex runs your missions.** With Codex CLI as your brain, missions, your specialists and your agent's other self now run on Codex, walled off: it starts in an empty folder, can't see your files, and can reach only its own model and Bento's tools. Before, all of them fell back to whatever provider model was left in settings, without saying so. On a machine that can't wall it off, the Missions tab says why and which model runs them instead.
- **Updates never offer an older version.** If updates follow a branch that is behind the copy you run (a test branch you followed once), About and Settings say so and offer "Follow master", instead of "0.100.77 available" on 0.100.96.
- **Build a flow in Bento.** Missions → Flows: name a flow and add its steps (code, a question for an agent, an app, a message), then **Record browser steps here** at any place. The Web window opens and what you do there goes into the flow at that spot. ⌖ X-ray shows the whole flow. `bento recordings new NAME`; your agent can make one with `flow_add_step`, on a card.
- **The Web window says why the browser won't start.** It used to say "the browser has closed". It now names the cause from Chromium's own words, and on Ubuntu 23.10 and newer, where AppArmor blocks Chromium's sandbox for Bento's own browser, **Let Bento's browser run** adds the one rule it needs (with your password). `bento browser allow`.
- **Each account keeps its own theme.** Picking a theme changed it for everyone who used that browser. It is kept with your account now, so it also follows you to another browser.
- **Several other selves, each with backups.** Settings → Agents → Other selves: add up to three, each on its own agent CLI, each with up to two brains it answers on when its CLI can't run. `@both` asks them all, and a choice is counted as a vote, as advice. `bento twin add|backup|drop`.
- **The Ledger reads in words.** Apps by name instead of ids, where each step came from instead of "via unknown", the chat and the question that led to it (tap to open), how far a remembered yes reaches, and connections the watcher ended.
- **The agent says Bento.** Prompts still said the old name, AgentOS, and a reply repeated it. A security notice is now mentioned only when you ask about security or it explains what happened, not tacked onto an answer about something else.
- **Connections say what is paused and what is only shown.** With Ask me on, code an agent runs, a tool server and an agent's terminal wait for your yes. An agent app like Codex and the shared browser are listed, not paused, and their rows say so.
- **Oversight can close a door.** On Exposure, a port other machines can reach has **This computer only** (Bento's page, linked teams) or **Stop listening** (new machines and device names), and a way back. `bento oversight doors`.
- **App Studio opens on a start page.** Every app is a card, with a box to describe a new one. The editor's panel tabs read in sentence case, and the change box is no longer squeezed by the model picker.
- **Missions is one list.** The Missions tab now lists every mission, department desks and ones you wrote included, grouped by company. Edit opens that mission, and the Edit tab calls them missions too (it said Flows).
- **Right-click the desktop to change its scene.** The menu has a Scene on this desktop row (Town, Devices, App Hub) and More scenes… for the rest.
- **Shortcuts are called shortcuts.** The tab, its heading and its button all say Shortcuts (they said Routines and New automation).
- **The App Hub shows a pinned widget once.** It was drawn on the hub's board and again on the desktop behind it.

## 0.100.96 — 2026-12-17

- **Each chat has a mode: Ask, Auto or Don't ask.** It's the select in Chat's header, and a new chat starts on your account's mode (Auto unless you changed it in Settings → Permissions → Chat mode). In Auto, code your agent runs in the sealed sandbox runs without asking, even after it read something from outside. Ask asks before each step that changes something; Don't ask lets it do what it may. Each change is a ledger row. `bento mode CHAT ask|auto|dont`.
- **One permission asked about too often is held.** If the same step is asked about or refused ten times in ten minutes, that one permission goes to Quarantine (the agent keeps working on everything else) and a toast says so with Review. Let it ask again or Never hold it from Permissions → Quarantine.
- **A mission has its own executor.** What a mission may use is on the mission: its own tools and MCP servers, the apps it may call, and how many times a day it may run. Open a mission and each permission is a switch, so you can turn one off without editing the mission. A mission with its own tools doesn't need a team. Past its run limit a run is skipped and says why.
- **A mission may call an app only if it says so.** Asking an app from inside a mission is its own permission (`app.call`), refused unless the mission names that app.
- **Missions and schedules are one app.** The tabs are Missions, History, Edit and Shortcuts. Your schedules are on the Missions tab under "Your agent, on a schedule".
- **A flow can do more than click.** Between the browser steps you recorded you can add code, a question for one of your agents, an app action, or a message to your phone. A step can use what the one before it answered (`{last}`). A flow with no browser steps runs without opening a browser. `bento recordings step ID --code …`.
- **An app's executor is in App Studio.** The Executor tab lists what the app may do as switches, from what its manifest asked for.
- **See what a mission or a flow does, and where.** ⌖ X-ray on a mission's details, or on a flow in the Web window's Recordings, draws it on the Stage: how it starts, who thinks, what it uses itself and where each part runs (the sandbox here, an agent's brain, an app's own executor, a server through the gate, your phone), what is turned off, and how the last run went. `bento stage xray NAME` in a terminal.
- **Chat can build on missions and flows.** Your agent can X-ray one (`mission_xray`) before changing it, and add a step to a flow (`flow_add_step`), which asks you on a card that shows the step. Both reach Claude Code, Gemini CLI and Codex through Bento's bridge.
- A code step in a flow now really gets the step before it's answer: as the Python string `last`, never pasted in as code.
- A mission's executor switches read in words ("the mission itself: use run_python (on this machine, in the sandbox)"), and a mission's details stay open after you flip one.
- **An app can bring its own agents.** Export an app with its team, and the person who imports it gets them as a company of its own ("<App> app"), picking each agent's brain on the way in. Your own company stays the open one.

- **A step in Chat updates its own card.** With an agent app as your brain (Codex, Claude Code), a chat with several turns showed steps as "running" for minutes and a granted one as "awaiting approval": each turn numbered its steps from 1 again, so a finished step updated an older turn's card. Every step's id is now its own.
- **Tap a step to see more.** A running step opens to what it was asked to do, a finished one to what it did, and one waiting on you brings up its approval card. A waiting step says "awaiting approval · tap".
- **Codex's messages are separate paragraphs.** Two of its messages in one reply were glued together ("…remains disabled.### Bento").
- **Toasts show above dialogs.** Adding an agent to a company said "✓ added" under the people dialog's blur. A floating approval card is above dialogs too.
- **The World reads in a dark room.** The greeting, the date, the suggestions and the Brief line are white on a shade whatever your theme, the prompt bar is solid and keeps clear of your lead's question, and names in a row of people no longer lie on top of each other.
- **See everything inside a mission.** Details on a mission opens its whole flow in order: how it starts, what it is told, who works on it and on which brain, what it may reach, where it delivers, and its last run step by step. `bento job show NAME` in a terminal.
- **Each Missions tab says what it is.** One line under the tabs: Run, History, Build (the parts inside each mission), Schedule (plain prompts on a timer) and Routines (desktop shortcuts you run with a click).
- **An MCP tool that only reads stops asking again and again.** A tool its server marks read-only, or one you mark in MCP Servers, is treated like fetching a page: after the agent has read something from outside, a stock lookup runs and placing an order still asks.
- **Every approval in one place.** Permissions → Approvals lists each yes you asked Bento to remember (from a card here or on your phone), how long it lasts, and the questions asked lately with how each ended. Keep one for good, switch it to refuse, or remove it.
- **Listening keeps out of the way.** Jarvis mode listens from a small panel at the bottom left, so you can keep using the screen. ⤢ makes it full screen, and your browser remembers which.
- **Private registries.** A registry you add can need a sign-in: its token is kept in your vault and sent only to that registry's own host. An admin can add one on the company's own network. `bento registry add-source WHERE --sign-in --own-network` from a terminal.
- On a phone, the Store's row of kinds no longer squeezes its words together ("AgentsSkills").
- **A schedule on Claude Code, Gemini CLI or Codex can deliver.** A scheduled job was forwarded with none of Bento's tools, so "send me Nifty insights every 5 minutes" on Codex could neither read INDmoney nor send the Telegram message, and nothing said so. A job now gets a small door: your own Telegram or WhatsApp, a notification, a report, a Brief item, your memory, and the services you connected, each step through the gate. No hand-overs.
- **A second account can write in its own workspace.** When the machine's sandbox folder was shared with another account only, a second admin's agents were refused there and in their own workspace, so reports and saved files failed. Its own workspace is its sandbox now.

## 0.100.95 — 2026-12-16

- **A scene can go to the registry.** A World you built has a ⇪ on its row in the World's menu: it opens the publish card on Scene with that world chosen. A scene is the setting, its look, the feelings it names and its growth ladder, all choices from lists Bento already draws, so nothing in one runs. What happened in the world on your machine never goes with it. `bento registry push scene WORLD` from a terminal.
- **Get somebody else's scene.** Store → Registry → Scenes shows what each is in words. Adding one puts it in the World's list as a new world; yours are kept and nothing opens by itself. `bento registry get scene/NAME` at a terminal.
- **A company can open on a World of its own.** With World as a company's scene, Settings → Companies → Its desktop has a World row, and Keep this scene keeps the world showing. Two companies on the World scene each open their own. `bento company look scene world world ID`.
- The Bento Registry's own server needs its update before it lists scenes. Until then a scene travels through a registry you add.

## 0.100.94 — 2026-12-16

- **A mission can keep a database of its own.** Declare its tables in the mission (Missions → Build → Tables it keeps between runs, or `bento flow add … --table`), and each run reads what earlier runs left and records what it did. So a daily mission carries on from yesterday instead of starting again.
- It is the mission's own file, apart from Bento's and every other mission's, encrypted and backed up like the rest. It holds rows only, and only that mission's own run reaches it. `bento flow db NAME` shows its tables and row counts.

## 0.100.93 — 2026-12-16

- **A company can open on a scene and a theme of its own.** One company on the Mind, another on the Office in a dark theme. Open the company and the desktop follows, on every screen of yours. Set it from the desktop's own menu (Keep this scene for the company), in Settings → Companies → Its desktop, or with `bento company look`. A company that never chose shows what the desktop shows, as before.
- **Add people to a company from anywhere.** ＋ People on a department in Companies & spaces lists who is in it and everyone who could join. Add seats somebody, Move here takes them out of another company after a yes, Take out leaves them your agent. It works for a company you aren't in. `bento company add` and `bento company leave` from a terminal.
- **A department's desk takes on whoever joins.** Somebody put in a room after the company was set up was never handed work, because the desk's list of people was written once.

## 0.100.92 — 2026-12-16

- **A recording can run as a mission.** Schedule… on a recording opens Missions with it chosen: say what to do with the result, when, and where the answer goes. The mission replays it, reads the page it ended on and does what you said. Any mission can list recordings its agents may replay. `bento job add replay-recording --recording NAME --then "…"` from a terminal.
- **The consent is for the recording's steps.** A recording changed after the mission was set up is refused until the mission is saved again. A step that posts, sends, pays or deletes asks you each time unless you chose otherwise for that mission.
- **Your vault can type a recording's password.** Under a recording's Steps, type a password once and press Keep in my vault. A replay then types it for you, so it can run while you're away. Your agent, the Web window, a page read and a picture of the page never show it.
- **Your secrets lists what the vault keeps.** Settings → Accounts → Your secrets shows each secret by what it is for and when it was put away, never its value. Revoke stops one being used without throwing it away, and Reinstate puts it back. `bento vault revoke|reinstate NAME` from a terminal.
- **Stop ends a replay that is waiting for you.** It kept asking for five minutes after Stop was pressed.
- **A password field's contents are never read back as its name.** A sign-in field with no label could show what was typed in it to an agent reading the page.
- A replay whose step was refused with nothing but a tag carried on as if the step had been done. It stops now.

## 0.100.91 — 2026-12-16

- **Chromium comes with Bento.** The Web window, recordings, Stage pictures, app screenshots and printed pages need a Chromium browser, and a server, a container or a fresh machine often has none, so the Web window fell back to a page that only opened links somewhere else. Now the installer downloads Bento's own browser as one of its steps, the cloud image is built with it, and an install that has none gets it at its next start. It is Google's Chrome for Testing build of Chromium (about 170 MB), fetched from Google into `~/.local/share/bento/browser` with no admin password, and Bento uses it ahead of any other browser on the machine.
- **You can leave it out:** `--no-browser` for the installer, `--build-arg BROWSER=0` for the image, and Settings → System → Browser or `bento browser auto off` for the fetch at a start.
- `bento browser` shows which browser Bento uses and has `install`, `update`, `check`, `remove` and `auto`. The Web window offers the download when Bento has none.
- **A new build is tried before it replaces the one that works.** One that won't start is thrown away and said in a sentence. On a bare server Bento reads which system libraries are missing and prints the command that installs them.
- **It says when it's old.** After 45 days Settings → System → Browser and `bento doctor` offer the update.
- On a Raspberry Pi there is no such build, so Bento points to the system's `chromium` package.
- **A tab in the Web window is named by its page.** Every tab used to show its address.
- Not run yet: the download from Google itself (this was tested against a stand-in) and the macOS build.

## 0.100.90 — 2026-12-16

- **Recordings: do a browser task once and replay it in a second, with no AI steps.** In the Web window press Record, do the task, and name it. A replay finds each step on the page and does it, so it survives a page whose layout moved and stops with a sentence when a button is gone. Six steps across three pages replayed in 0.7 to 0.8 s here; an agent doing the same steps one at a time took 3.3 s and seven model calls before any model time. See [Recordings](docs/recordings.md).
- **Your agent's browser work is offered as a recording.** After a turn in which it worked in the browser, the chat offers to keep the steps. Next time it replays them (two model calls where there were seven), and you can replay them yourself with none.
- **Say or type a name and it starts.** A recording's name, "open" plus an app or a place, and a few window actions are matched on your desktop before anything goes to a model. In Jarvis this happens as soon as the name has been said.
- **Passwords and codes are never kept.** A replay stops at that field and the Web window asks you. An address is kept without its sign-in parts.
- **A replayed step is decided like any browser step.** Each one is in the ledger. A replay that posts, sends or pays asks first, and at the default autonomy your agent's replay is one card listing every step.
- **Your agent's click by words now only lands on what can be seen.** It used to click a button inside a hidden panel and report that it had. It also finds a plain element that acts as a button.
- `bento recordings` lists, shows, replays and removes them.

## 0.100.89 — 2026-12-16

- **The "a program was ended" security popup no longer keeps coming back.** A tool server started with `npx` or `uvx` fetches from a registry at every start, and a registry answers at many addresses. Always remembered one address, so the next start asked again, nobody saw the card for two minutes, the program was ended and the alert was raised. The card now names the registry ("registry.npmjs.org, where npm packages come from") and Always covers the name. The same program ended for the same place is said once a day, and Review on the alert opens Oversight → Connections, where it can be allowed.
- **Tool servers survive a restart and an update.** After a start with nobody at a screen, a tool server that asks where it may connect now waits for you, paused, with the card on your screen when you open Bento. It used to be ended after two minutes, so every restart lost them. Every account's tool servers start with the machine, and one whose key only opens while you're signed in is tried again when you sign in.
- **Changing one tool server no longer restarts all of them.** Only the one you changed starts again. A save used to drop every server's session, mid-task included.
- **A tool server says what happened to it.** In MCP Servers it reads *waiting for your answer* while it's paused, and *ended* with the reason and a Review button when it was stopped. One that was ended after it had connected used to go on reading "connected" while every call to it hung.
- **Send now: a message you add reaches whoever is working.** When your agent has handed work to a department, press Send now on the waiting message (or Ctrl+Enter, ⌘+Enter on a Mac) and the specialists read it at their next step. The chat says who took it in. Measured on a real server: a specialist followed it 1 second after it was sent, at its next step; before, it heard nothing and the message ran as a separate turn afterwards.
- With Codex or Gemini CLI as the brain, a message sent while it works reaches your agent with the answer to its next Bento tool call. It used to wait until the whole turn was over.
- A question about a program that has since gone (its tool server was restarted or switched off) leaves the screen at once. It used to stay until its time ran out.
- An open MCP Servers window follows a server's state by itself. It used to change only when something was saved.
- Oversight → Connections shows the same program reaching the same place as one row with a count.

## 0.100.88 — 2026-12-16

- **Your agent searches for the services a job needs, then asks which you have.** Some work needs an account somewhere: trading needs a broker, a video needs a video model, invoices need your accounting software. Asked "I would like to trade in the stock with AI", it named one broker. It now names the services people in your country use, searches for each one in Bento's checked list, the public MCP registry, npm and GitHub, and asks which you have an account with, saying for each whether it is ready to connect, written by somebody else, or not found. Chat shows a button for each. Measured with the real Claude Code in India: it searched for ten brokers in one step and listed Kite, INDmoney and Upstox as ready, Angel One, Dhan, Groww, Fyers, ICICI Direct and Kotak Neo as written by others, and 5paisa as not found, in 9 seconds. Connecting INDmoney then took 5 seconds and one card, where it had taken 40 seconds, eleven tool calls and four cards.
- **It works for any kind of work, because the list is a search.** "Send this month's invoices from my accounting software" searched for Zoho Books, Tally, QuickBooks, Xero and six more. "Make a video of my character" searched for Higgsfield, Runway, Kling, Pika, Veo and others, and said Bento's own video tool needs a Google key; before, it said the video tool was ready when it wasn't. A match has to name the service: a search for "Dhan" no longer offers "Dhanvrit". `bento services stock trading --names "Dhan, Fyers"` runs the same search in a terminal.
- **INDmoney, Upstox and Runway are on Bento's checked list.** Each server was checked before it went in: it answers and supports one-step sign-in. INDmoney's connector reads and can't place orders.
- **The weekly reading can propose one line for the soul.** When you corrected how your agent behaves more than once, it may propose one new line, or one existing line said better. The card shows the line as it is now and the line it would become. A yes changes that one line, and **Undo** puts the soul back for 30 days. A line about what the agent may do, or about skipping a question to you, is dropped before you see it. `bento suggest undo KEY` does the same in a terminal.
- **An app's side panel knows how the app is running.** It knew the app's code and nothing else. It is now told the version, what the app has stored, how many rows its tables hold, when its schedules last ran, the services it needs that aren't ready and what it was refused. Asked why an app showed nothing, it answered "INDmoney isn't signed in, and the call was refused 6 times" in 7 seconds without changing anything.
- The card for connecting a service from Bento's checked list no longer says it "downloads and runs external code". It says you sign in to it yourself and nothing is downloaded.
- With tool narrowing on (`tools.scope`), the tools your words match always get four places. The list of tools every turn keeps had grown to 29 of the 30 offered, so "commit this and push it" was shown only one of its two tools. Narrowing now starts at a quarter of the window, up from a fifth: the tool list had reached exactly a fifth of a 128k window, so one more tool would have started narrowing every cloud model set to `auto`.
- The guide for the agent now has a table of where the soul, your memory, a chat's notes and the knowledge graph reach: every chat surface, phones, an app's panel, schedules, specialists and apps.

## 0.100.87 — 2026-12-16

- **Bento knows what it can do here.** Your agent now reads, on every turn, which AI answers, whether missions can run, and whether your team, mail, calendar, Telegram, WhatsApp, the browser, tool servers and voice are working, waiting on a step or not set up. It read none of this before, so it told people it couldn't do things it could. A new `about_me` tool gives it the full picture, and it is told to check before saying "I can't".
- **How I'm doing**, a new tab in the Brief. It counts your answers in the last 14 days and how many fell short: stopped by you, corrected by you, asked again, ended in an error, claimed a step that never ran, or said it couldn't. Each one is listed with what you asked and what happened. **Not a problem** takes one off the count.
- **A self-check every night.** Bento checks its database, disk space, missions and what Oversight calls broken. It also asks the AI one short question, and asks it to call one harmless tool through the permission gate, where the proof is the ledger row. What is broken goes into your Brief under Needs you with a button to the place that fixes it, and is marked done when the next check passes. The two AI checks cost two short calls a night and can be switched off.
- **Suggested**, a new tab in the Brief. Bento proposes things it thinks you'd want: turning on a mission you left off, a daily schedule for a question you asked on three mornings, picking up an offer left open in a chat, using mail or a calendar you connected. Each card says why and what a yes would touch, with **Not now** and **Never**. Nothing happens until you say yes, no agent can say it for you, and every answer is a ledger row. At most three new cards a day; saying Never twice to one kind stops that kind.
- **A weekly reading.** When a few answers fell short, the AI reads them and writes what keeps going wrong. It may propose a way of working, a skill or a note, which wait under Suggested marked as the AI's. It can't propose a change to a permission, a security setting or a password.
- `bento self` and `bento suggest` show and answer the same things in a terminal.
- Two questions that differ only by a number are no longer treated as the same question.

## 0.100.86 — 2026-12-16

- **An app's side panel changes the app, and the window shows it.** A version the panel saved never reached the open window, so you kept seeing the old app. The window now loads every new version, from the panel, App Studio, a roll back or a merge, and says **Now version 8** with Undo and Publish. The panel is also told that in an app's panel the result is the app working: asked to connect a service the app said wasn't connected, it had tested the service itself and left the app as it was.
- **A version menu in every app's title bar.** It shows the version, publishes it to the Bento Registry, rolls back to any of the last versions (saved as a new version, so nothing is lost), and opens App Studio. `bento studio versions APP` and `bento studio rollback APP N` do the same in a terminal.
- **Pull and merge.** When the registry has a newer version of an app you installed and then changed, the window offers it. It shows the new version's consent screen, then keeps your changes: a clean merge is saved at once, and when both sides changed the same lines the app's side panel finishes the merge with the AI and saves the result. The registry's own file is kept as a version, so the next update is measured against it. Updates from the Store merge the same way.
- **What an app is waiting on.** App Studio's Permissions tab starts with each MCP server the app needs that isn't added, switched on, signed in or granted, each with the button that fixes it. The app's window says it in a line, an import says it once, and `bento studio needs APP` lists it.
- **An app's MCP servers are asked for and travel with it.** The scan now reads every MCP tool name in the app's code, not only `appTool('mcp_…')` written in place, so a tool kept in a setting is asked for. An agent's edit that makes the app ask for something new puts its permissions back to you. The registry's package now lists the servers the app needs, as the file export did; a server named in the code that wasn't set up travels by name and is asked for on import.

## 0.100.85 — 2026-12-15

- **Codex can run commands and edit files on Ubuntu.** Codex sandboxes every command with bubblewrap, and Ubuntu won't start that sandbox inside Bento's jail, so every Codex shell and edit failed with "No permissions to create new namespace" (an App Studio build on Codex read nothing and wrote nothing). Bento now checks once whether this machine allows a sandbox inside the jail. Where it doesn't, Codex runs with its own sandbox off and the jail keeps its promise: read-only stays read-only, and writes go only to the folders the run was given.
- **Stopping Bento always ends, and starting it waits for that.** After an update, `systemctl --user stop` waited the full 90 seconds before systemd killed the old server, and `bento service start`, queued behind it, gave up after 30 seconds with "systemd refused". Every step of a stop now has its own time limit, open requests get 15 seconds, and the server exits by itself 40 seconds after it was asked to stop. A chat it was answering still carries on at the next start. `bento service start` and `restart` now wait out a stop that's still running, and if one is still going they say so and how to end it. A new service file stops within 45 seconds.

## 0.100.84 — 2026-12-15

- **App Studio has a Map of everything an app reaches.** The app in the middle; around it the Bento tools it calls, the AI and your agent, the MCP servers it uses, its own data and database, what runs for it on a schedule, what it offers your agent, the chats it was built in (Chat, Telegram, WhatsApp or App Studio), and anything the ledger saw it do that its code no longer names. Each thing says whether it's allowed, how often it ran or was refused in the last 30 days, and has the button that changes it. `bento studio map <app>` in a terminal.
- **Your agent's other self sits beside it in the Office and the Town.** The same face, drawn as a copy with a bright edge and its CLI on a tag. It steps out of your agent the first time it appears, and a line of light joins the two desks while it works. In 3D and the Town it has its own desk in your agent's room. Everywhere else its face is your agent's, with a coloured ring.
- **Double-click the desktop to put the windows away.** A double-click on the wallpaper or the scene minimises this desktop's windows so the Town (or whatever it shows) is in view; another brings them back. A double-click on the strip of agents in a chat, or on a huddle, opens the Office.
- **The ethics reviewer stops ratcheting a chat up on a mistaken reading.** It was shown one line of a script, so it guessed; a read-only database query came back as "destroys data", every concern added 4 to the chat's score, and at 10 every step had to be typed. It now reads the whole step and what Bento measured from it (reads, writes, deletes, connects), is told a step that only reads is fine, and its concern counts towards the score once an hour. The step it questions is still asked for by typing. Its card says "the ethics reviewer has a concern" instead of "it would affect someone else".
- **Codex offers its current models.** GPT-6.3 Astra (`gpt-6.3-astra`, the most capable), 6.2 Astra, 6.2 Sol, 6.1 Sol and 6 Luna, read from Codex's own list and OpenAI's page. `gpt-5-codex` and `gpt-5` are gone from the list; a choice you already saved is kept. GPT-6.3 Astra is in the OpenAI provider's list too. Codex 0.177 or newer is needed for 6.3 Astra.
- **A hand-over from a lead on Codex shows once.** Codex named its calls to Bento's own tools `bento.delegate`, so Chat drew each one twice beside the step Bento showed.


## 0.100.83 — 2026-12-15

- **Codex starts in the jail after it has been used once.** Codex writes its working databases into `~/.codex` every time it starts. The jail laid a read-only blank over each one, so a Codex you'd already used stopped with "failed to initialize in-process app-server client". Each Codex run now gets a fresh, private `~/.codex` that's thrown away afterwards, with your sign-in brought in. Your own chat also sees your Codex sessions and settings; Bento-Codex and other specialists see none of your Codex history.

## 0.100.82 — 2026-12-15

- **Codex starts when it was installed with its own installer.** Codex's installer (the one its page gives first) keeps the program inside `~/.codex` and points `~/.local/bin/codex` at it through a link. Bento's jail hides the rest of `~/.codex`, so that link was gone and every Codex run, Bento-Codex included, stopped with "No such file or directory". The jail now keeps every link on the way to a program. Installs with npm or Homebrew were not affected.
- **A CLI's hidden settings read as empty instead of refusing.** On a run that isn't your own chat, the jail hides a CLI's settings files. They read as "Permission denied", which Codex treats as fatal. They now read as an empty file (`{}` for JSON).

## 0.100.81 — 2026-12-15

- **An app can keep its own database.** An app that keeps rows that grow declares its tables in its code, and gets a database of its own: a separate file on your machine, apart from Bento's, that only that app can read or change. The tables and their columns are on the permission screen, and the file is made only when you approve. An app from the Store or the registry gets the same, read from its own code on your machine. The app reads and changes rows with `appDB`, and can't add tables, touch another file or change a setting. A new table later asks you again. It's encrypted, goes in your backups, and is deleted with the app. `bento studio db <app>` shows its tables and row counts.
- **Auto in the sandbox: code after web reading stops asking, without losing its guard.** When an agent has read a web page, every later code step used to come to you and couldn't be remembered. Now that card has **Auto in the sandbox**: for the rest of that chat (up to a day), its code runs without asking in a sealed sandbox with no network, able to change files only in its sandbox folder. A script that reads as deleting files, installing software or touching keys still asks. Needs bubblewrap (Linux).
- **Your agent can have an other self on another agent CLI.** Bento on Claude Code and Bento-Codex on Codex CLI, with one soul, memory and company. Start a message with `@both` for a second opinion with both answers side by side (or choose every question), talk to it by name, let your agent hand it work, and it answers first when your agent's brain is down. Settings → Agents → Lead agent → Other self, or `bento twin`.
- **A chat's trace includes the app it built.** An app asks for permission as itself, so ⤓ JSON of the chat that built it showed an empty ledger while you were being asked at every step. The file now carries that app's grants and every decision made for it since the chat began.
- **An app's save that's too big is refused, not cut.** Saving more than 200 KB with `appData` used to cut the data off mid-way, which broke it and lost what the app had saved. It's now refused with a sentence, and what was saved before stays.

## 0.100.80 — 2026-12-15

- **Signing in to an MCP server works from anywhere.** Higgsfield, Canva and the other sign-in servers now send you back to the address you're using Bento at, on the port it's really on. When a browser can't come back (a phone on plain http), Bento asks you to paste the address the tab ended on. The sign-in tab opens the moment you press the button, so Safari doesn't block it, and a sign-in your agent or another screen started arrives as a toast with Sign in.
- **Railway and MCP sign-ins work over Tailscale.** Reached at a Tailscale address on plain http, a sign-in used to come back to 127.0.0.1 on your own laptop. The card now offers your machine's https address on the tailnet first, turns it on with `tailscale serve` when it isn't, and says the one-time Tailscale switch when one is needed. A machine that uses accounts can now publish to the tailnet too: it used to ask for a passphrase it didn't need.
- **An approval card says what a command is for.** A command that runs a script, like an app's `python3 trade-engine/engine.py eyJpZCI6…`, used to show only that line. The card now says which file it runs and what that file says it is, decodes the job handed to it in base64, and puts each point on its own line.
- **Always on a script stops the repeats, and still asks if the script turns destructive.** Remembering an app's `python3 engine.py …` covers its next jobs. Each run reads the script again, and when it now reads as deleting files, installing software, needing admin rights or touching keys, you're asked again.
- **A server that won't connect says why.** Can't be reached, isn't an MCP server, wants a key, or wants a sign-in, in a sentence on its card. A server added by address that wants a sign-in is switched to signing in by itself, and your agent tells you when a server it added is waiting for you.
- **Finding a server goes online.** Searching used to read a half-downloaded copy of the registry and find nothing. Until the copy is complete it also asks the registry online, and Bento's own list comes first, so searching "higgsfield" gives Higgsfield's own server.
- **Your agent asks once how you want a kind of work done, and remembers.** When it could do a job itself or with an extension, it starts and asks in one line which you want from now on. Your answer is kept for that company (or every company) and that agent, and used without asking again. See and forget them in Settings → Companies → Your ways, or with `bento ways`.

## 0.100.79 — 2026-12-15

- **A story saves as a real PowerPoint deck.** Save as PowerPoint used to give one photograph of each scene. Now each scene is built from its own data, so every slide can be edited: numbers are tiles, a chart is a PowerPoint chart with its numbers in it, a table is a table over as many slides as it needs, steps are numbered cards, a timeline is dated markers, a map comes with its places and values, and a blueprint is its numbers, a card for each part and a slide for each part with more to say. What the agent said is in the speaker notes.
- **A chat cut off by a restart carries on.** If the server stops while it is answering (an update, a crash), the answer is picked up in the same chat a few seconds after it starts again, once, and the agent checks what it already did first.
- **Updates check themselves in seconds.** An update used to run the whole test suite before it kept the new code, which took minutes and much longer on a Pi. It now checks that the new version starts and runs a few fast tests. The whole suite, or no tests, are a choice beside Update now and `bento update --tests full|none`.
- **Every setting can be found by its words.** The prompt bar, the app wall and now Chat find any setting by name or by what it does: "remote" gives Remote access, "jail" gives the folder jail and Oversight's Exposure. Bento builds this list from its own Settings, so a new setting is found the day it is added. What only an admin can change isn't offered to people who aren't admins.
- **Chat suggests as you type, and the agent opens a setting when you ask.** The first suggestion is what you typed, and Enter sends it as before; under it are the settings your words name, opened with ↓ and Enter or a tap. "Open the folder jail" asked of the agent opens it on your screen, on every brain.
- **The prompt bar is easy to read when you call it up.** After Ctrl twice, the bar and its list let the scene show through them; they are now solid enough to read over any scene. Menus, dialogs and answer cards got the same.
- **A dark Town says why.** When the browser can't draw the 3D office, or stops drawing it, Bento draws the flat one with a sentence saying why, and what broke in the page is written to Logs, so a problem in Safari on a Mac can be read on the machine.

## 0.100.78 — 2026-12-13

- **Bento starts faster on Railway.** Every start there is a fresh copy of the image, and Bento used to compile itself and check its environment each time before it could answer. Both now happen once, when the image is built. Measured on a fast machine, compiling alone was 3.5 s of a 5.2 s fresh start; a check on every change to the image times the published image beside the new one.
- **Bento has a Railway template.** It describes the whole machine in one place: the image, its password, its disk, its address and its health check. Once it is published, your Bento deploys it in one call instead of making each part, and a Deploy on Railway button can start a Bento for somebody who hasn't got one. Bento checks a template before it sends your password with it, and makes the parts itself when the template isn't Bento's. `bento cloud railway template` says how to publish it and gives the button.

## 0.100.77 — 2026-12-12

No release notes were written for this one; the commits since 0.100.76 are what changed (`bento update` lists them).

## 0.100.76 — 2026-12-12

- **A Bento on Railway passes Railway's health check.** Railway checks a new deploy by asking for Bento's sign-in page under its own name, `healthcheck.railway.app`. Bento refused any name it didn't know, so the deploy started, waited five minutes and was marked failed. Bento now answers that name, for that page only and only when it runs on Railway.

## 0.100.75 — 2026-12-12

- **Bento's container builds again, on Railway and as the published image.** It installed its dependencies before it knew which Python to use, so it took the newest one (3.15). One dependency has no ready-made package for 3.15 and the image has no compiler, so the build stopped. That is why the published image was never made and why Railway's build from GitHub would fail even with GitHub linked. It now uses the Python the project names (3.13).

## 0.100.74 — 2026-12-11

Railway, from the first run on a real account:

- **Railway brings you back to Bento.** Opened over https (Tailscale's `.ts.net` address, say), signing in returns you to that same address and Bento opens on the card with "Signed in to Railway. Next, set it up." Railway only allows a plain-http return to 127.0.0.1, so over plain http from another device the card shows the box to paste the address into, open, with a sentence saying why. The page Railway returns to says the next step and has a Back to Bento button.
- **A build Railway refuses says what to do.** "User does not have access to the repo" meant the Railway account isn't linked to GitHub, which Railway needs even for a public repository. The card says so, and **Try again** carries on with the project, disk and address already made, so it never makes a second project. Bento's image is now published too, and once it can be pulled Bento starts from that and needs no GitHub link.
- **Remove works.** The sign-in could make projects and not delete them, so Remove read "Not Authorized". Bento now asks to manage the workspace you tick. With an older sign-in, Remove says to delete it on Railway's page or sign in again, and once it's gone there, Remove notices.
- **Signed out, the card asks you to sign in again** before it can remove anything. **Signing out while a cloud Bento runs asks first**: sign out only, or delete it and sign out. The terminal asks the same.
- A deploy that stopped on an older Bento shows the same plain words, and the sign-in when you're signed out.
- `bento cloud railway retry` in a terminal.

## 0.100.73 — 2026-12-11

- **An update on a machine with accounts ends cleanly.** After updating, Bento offered what's new to set up by running `bento setup --news`, which needs to know whose setup it is. With several accounts it ended the update on "this machine has accounts, so a command has to say whose". It now names the command with `--user` and the accounts, or runs it for the person in `AGENTOS_USER`.
- **`bento service here` reads the copy it just started.** The service's Python is a link into the system, and following it lost the folder, so after moving the server it said "nothing answers on port 8321" while it was answering. It now says which copy answers, and says so when it can't tell.
- **`bento service logs` shows whole lines.** The journal's pager cut every line at the edge of the screen.

## 0.100.72 — 2026-12-10

- **`bento version` says what the server is on.** It printed the terminal's copy and said nothing about the server, which is what a browser or a phone gets. It now adds a line: the server runs this version, or it started before the code arrived and still runs the code from before, or it runs from another folder and which version that is.
- **An update with nothing new to fetch still loads code the server never loaded.** `bento update --apply` used to stop at "nothing changed" when the files were current and the server had not restarted into them. It restarts now. `bento update` says so too.
- **An update that can't fetch over SSH fetches over HTTPS.** A copy whose SSH key is missing or refused used to stop at the download every time. When its remote is the same GitHub repository, the update now reads it over HTTPS, which needs no key for a public repository. Nothing in the folder is changed.
- **A failed download says git's own reason**, where it said "no network, or the branch is gone".
- **`bento update` no longer vouches for a copy it couldn't check.** When the folder the server runs from couldn't be fetched, it was reported as "current too". It now says it couldn't be checked, why, and which version it is on.
- **`bento update --apply` reaches the server's folder when the terminal's copy is already current.** It stopped at "up to date" and then said to run `bento update --apply`, which was the command just run. It now goes on to update the folder the server runs from and restarts once.
- **`bento service here` makes the server run this copy.** With two copies of Bento on one machine, the terminal's `bento` could update one while the server ran the other, so a phone kept getting the old one. `bento service status` now says which copy the service runs, which copy holds the port, and any drop-in that points it elsewhere. `bento service here` shows what it will change, asks, then moves that drop-in aside, points the service at this copy, stops a server the service didn't start, and checks the port answers from this copy. Linux only.
- **Reinstalling the service restarts it.** `bento service install` from another copy wrote the new unit and left the old server running until the next reboot.
- **A restart that left the old server on the port is a failure.** A server started by hand keeps the port when the service restarts, and the old code kept answering under a line that said restarted. It now names that process and how to stop it.

## 0.100.71 — 2026-12-09

- **Put Bento on Railway by signing in.** Settings → System → Put Bento in the cloud now starts with Continue with Railway. You sign in on Railway's own page, and Bento makes the machine there with its disk and its address. No form to fill in, no storage bucket, no card. Railway's Free plan is $5 of usage a month, and Bento should use about $1.50 of it.
- **The new machine pairs itself.** It comes up already paired as this computer's standby, with no code to type. Untick that to use the cloud Bento on its own.
- **You see what will be made first**, and each step as it happens. A deploy that stops says where and keeps what it made, so nothing in your Railway account is deleted unless you press Remove.
- **In a terminal too**: `bento cloud railway deploy`, with Bento running or not. Signing in from another device or over SSH works by pasting the address your browser ended on.
- **Not yet run on a real Railway account.** It is tested end to end against a stand-in written from Railway's docs, and the parts that need no account were checked against Railway itself. Render's button, Fly.io and your own server are still there, under Other ways.

## 0.100.70 — 2026-12-08

- **Bento on a phone is a phone app.** Five tabs at the bottom: Home, Apps, Chat, Brief and More. Home shows your agent, what is waiting for your yes, what is open and the apps you use. One app fills the screen at a time, with a back arrow, and the phone's own back button works. More → Desktop layout brings the old layout back.
- **Chat's message box is one tidy row on a phone**: picture, your words, microphone, send. It was two rows with the buttons hanging over the text, and it drew a second outline inside the first when you tapped it. The two pickers at the top share one row.
- **An app space.** Apps is every app as an icon, your own first. Press and hold one of yours to see the sandbox it runs in: what it may reach, what is blocked, and a door to change it.
- **Put Bento on your home screen.** A card on Home and More installs it on Android in one tap and shows the two taps on an iPhone. It opens full screen from its own icon, in Bento's colours, with shortcuts to Chat, the Brief and Apps. On a plain HTTP address the card says you're getting a shortcut, and that a secure address gives the full install.
- **When your Bento can't be reached**, an installed Bento says so on its own screen and opens again by itself when the machine answers. Nothing of yours is kept on the phone.
- **A chat turn that can't start says so.** A wrong value in the config could end a turn before it began, and Chat sat on "working" for good. It now ends with the reason, and that config value is read safely.

## 0.100.69 — 2026-12-07

- **Start a company from an industry.** Eight ready companies: healthcare practice, SaaS company, e-commerce store, D2C brand, restaurant or café, real estate agency, agency or consultancy and small manufacturer. Each comes with the departments that trade has, people whose personas fit it, the missions it runs every day or week, an office that looks the part, and an icon of its own drawn in the same style as the rest of Bento. Pick one in Settings → Companies → New company, the Office's Company panel or setup's company step, give it your name, see exactly what it makes, and Add it. It opens beside the company you have, with everything switched off until you switch it on.
- **Ask your agent.** "Set me up as a restaurant" starts one from the pack, after you say yes on a card.
- **In a terminal:** `bento company industries` and `bento company industry ID [NAME] [--yes]`.
- **Work goes to the team, every time.** Bento reads each request against your departments and specialists and tells your agent who does it before anything else, with the words that matched. Conversation stays with your agent; standing work becomes a mission; asking for a tool goes to finding one. In firm mode (the default) your agent's own shell, file-writing and web tools are off for a request the team does. A hand-over still passes your permissions and ethics as before.
- **It learns who does what.** Every request that was work is filed with what your agent did. A hand-over that came back teaches its words to whoever did it, and so does addressing a department yourself. See it, set the mode and forget anything in Settings → Companies → Handing work over, or `bento company route`, `handoffs`, `handoff` and `routes`.

## 0.100.68 — 2026-12-07

- **A new mark.** Bento's triangle is now a bento box that smiles: the two top compartments are happy, closed eyes and the long one below is a smile, white on Bento's indigo. It's in the menu bar, the start menu, the boot screen, About, the sign-in and unlock pages, the app icons you add to a phone's home screen, the desktop launcher, the Raspberry Pi's boot logo and the README. The sign-in page moved from teal to Bento's indigo with it.
- **Registry pictures come out right.** Apps photographed for the registry were drawn dark and empty: the headless browser that takes the pictures was stopped by Chrome from reaching Bento at all, so an app's example was never saved and its widget showed nothing. Now the app reaches Bento, its example data shows in every picture and the widget, and it's photographed in Porcelain on a light backdrop, as the site and the Store show it. The same fix lets an agent use an app's services again on recent Chrome.
- **Bento's own apps carry an icon and pictures.** The five apps Bento publishes to the registry now have an icon each and photographs of them running, kept beside their packages and named inside the signed manifest. `bento registry push app FILE` and the Store's Publish send them with the app.

## 0.100.67 — 2026-12-05

- **Oversight watches where the programs Bento started connect.** Code an agent ran, an MCP program and an agent's terminal are paused when they connect somewhere new, and the card asks you on your screens and phones: Allow once, an hour, always, or Deny, which ends the program. A new Connections tab lists every place they went and lets you allow or refuse an address, its domain or anywhere from now on. An admin can switch it to watch only or off. Agent apps and the shared browser are shown, not paused, and programs you start outside Bento aren't watched.
- **Ask AI what it means.** The connection card and each row in the tab have a button that asks your AI to explain the address and port in plain words. It explains and decides nothing.
- **In a terminal:** `bento oversight connections`, with `ask`, `watch` or `off`, and `explain ID`.

## 0.100.64 — 2026-12-04

- **The ledger's check says what changed.** When the chain doesn't check out, Settings → Permissions → Security and the Ledger's Check it now show which kind of break it is, the row as it reads now, and, when a copy on this machine still proves it, each field as it reads now and as it was recorded. `bento audit --verify` says the same.
- **A way back where one can be proved.** A ledger started again after its key was made is said as that ("nothing here was changed"), and can be checked from its first row. A changed row can be put back from a snapshot that still proves itself under the key. Each repair needs the word repair typed and is a row in the ledger. A deleted row or a lost key says it can't be brought back here.
- **Permissions → Flow and Map are readable on light themes.** Their cards fell back to near-black behind dark text.

## 0.100.63 — 2026-12-04

- **Oversight shows what the network sees.** A new Exposure tab lists every port Bento listens on, read from its own sockets: what each one is, and whether only this computer or every network can reach it. It also says whether a firewall is on (ufw, firewalld, nftables, or the macOS firewall). Listening on the network with no firewall is a high finding. Bento shows the commands to switch one on and doesn't run them, because a wrong rule can lock you out of SSH.
- **And what agents reach on the disk.** The folders agents may use, each read-write or read-only, and what a command never sees (every home, `/tmp`, `/run`, Bento's own data).
- **A strict jail.** **Make it strict** (or `bento oversight strict on`) shows commands only their own folders and the system's programs and settings. `/opt`, `/srv`, `/var`, `/mnt` and other drives aren't there at all. It covers agents' commands, the Terminal, agent apps like Claude Code and tool servers. It's off by default, because a tool installed under `/opt` won't run in it, and Oversight suggests it.
- **Somebody walking the API is noticed.** Thirty requests a minute from one address with no sign-in at all is an alert in Oversight. A browser coming back with an expired sign-in doesn't count.
- **A sign-in from a new place is said.** When an account signs in from a network and kind of browser it never used before, its own screens and its Telegram and WhatsApp chats are told, with what to do if it wasn't them. The first sign-in and sign-ins at this computer are only recorded.
- **Terminal:** `bento oversight exposure` and `bento oversight strict [on|off]`.

## 0.100.62 — 2026-12-04

- **Oversight: one place to see what is working, who can reach what, and what looks wrong.** A new app, and `bento oversight` in a terminal. It lists every protection, door and service with its state in a sentence; every agent, app, mission, linked machine, shared key, phone chat and webhook with what it may do and what it did this week; and findings sorted by how much they matter, each with the step that fixes it. Nothing in it is written by a model. [The guide](docs/oversight.md) has the whole list.
- **Hold one thing, or pause every agent.** Hold stops one agent, app, mission, linked team or shared key at the gate until you release it, and takes nothing it was granted away. Pause stops every step by every agent and starts no agent app until you resume; the desktop says so while it's on. No agent can lift either. On a machine with accounts an admin can pause the whole machine and hold something in an account they manage.
- **A report on a schedule, with what changed.** Weekly by default (off, daily or weekly): new findings, findings that went away, what appeared or was removed, and protections that changed state. Each downloads as Markdown, and the ledger with the security record exports as JSON lines for a log collector. You choose which new findings raise a notification.
- **A security audit from the outside, and 27 fixes.** Five reviews tried to get in the way an attacker or an outside agent would. Nobody with no account and no link got in. Past that line 27 things were found and fixed, one critical and seven high. [The report](docs/security-audit-2026-12.md) lists each with what could be done, the fix and what held. The ones you'd notice:
  - An installed app's background service could read any file on the machine. It now runs with no file access and can reach only Bento and the public web.
  - Any signed-in account could make the voice route read a file aloud. Spoken words are no longer passed where a program reads options.
  - A mission's permissions also applied to its specialists outside the mission. They now count only inside that mission's own runs.
  - A fetch that failed, and work handed to a department, a huddle or a mission, dropped the mark that makes risky steps ask after outside content. Both keep it now.
  - The ethics check could be walked past by wrapping a command (`bash -lc`, `eval`, `cd ~ && rm -rf *`, a write to a raw disk). It reads through those now.
  - Installing skills from a repository could copy a file from elsewhere on the machine into a skill, and replace a skill of yours by name. It does neither now.
  - The check that stops a key leaving in a shared agent or a published skill missed most current key formats. It knows them now, and a tool server's address and arguments are scrubbed too.
- **Smaller ones from the same audit.** Downloads are capped as they unpack. After your mail was read, an address with data in it asks first. A read-only git command can't start a program a folder's own settings name. A linked machine has an hourly ceiling and can't point this one at a private address. A non-admin no longer sees other accounts' shared folders, or learns whether a path exists in somebody else's home.
- **One thing to do on the website.** The registry keeps its own copy of the key formats that block a publish. Its weekly check will say the two differ until that copy is updated to match this release.
- **Train: a job that ends at once keeps what it said.** A training process that finished, or failed, in its first moment could have its last status replaced by "starting", and the job then read as "ended without finishing" with the real reason lost.
- **A hidden browser's first start is waited for.** The browser Bento starts for an app's background service, a Stage picture, a clip or a printed page had 30 seconds to answer its first command, and the first start after a boot can take longer, so the first try failed with a message that blamed the app. It now gets 90 seconds to start, and the message says whether the browser, the page or the app was slow. It also no longer waits on the desktop's message bus, which could hold a start for half a minute.
- **An app's background service gets its full minute.** The call gave up after 30 seconds while saying 60.

## 0.100.61 — 2026-12-03

- **No AI yet? Setup gets you a free one.** The brain step now starts with **Free, in the cloud** when nothing else is on the computer: sign in to Gemini, Groq or OpenRouter, press the button that opens the right page, make a key and paste it. None of them asks for a card. Bento checks the key and starts it on the model with the most room in that service's free daily allowance, and says what the allowance is. The paid services are their own choice next to it.
- **A second free key keeps your agent answering.** Free allowances run out, often late in a busy day. After the first key works, **Add a backup free key** takes one from another of the three. It never replaces the first one: when the first says its allowance is used up, the turn moves to the backup by itself. Without one, the chat now says the allowance ran out and what would keep the agent answering, instead of "rate-limiting this machine".
- **Groq is a provider.** Groq's fast open models (gpt-oss-120b and 20b) have their own row in Settings → AI providers, a `GROQ_API_KEY` is read at start, and they're priced in Usage. Terminal: `bento setup` offers the same four ways, the same check and the same backup.
## 0.100.60 — 2026-12-03

- **Antigravity CLI can use Bento's tools.** With Antigravity as the brain, every Bento tool it reached for (memory, the Stage, saving a deck, finding skills, your team) was quietly refused, so it said "noted" and kept nothing, and answered a deck request with text. Bento now allows the server under the name Antigravity gives it, and tells it the tools by those names. Missions on Antigravity had the same problem and are fixed too.
- **Your agent can make files from the start.** The agent app that answers your chats (Antigravity CLI, Claude Code) can now create and edit files in your workspace by default, so "make me a deck" ends in a file. Running commands still needs your tick in Settings → Executors. If you never changed that list, it moves to the new default once; a list you chose stays.
- **What you tell it builds up.** Bento's own memory-keeping after each turn now uses the brain you chose when there's no other model to ask, so a machine running only on an agent app learns too. Your agent is told that saying "noted" keeps nothing, and to save a procedure that worked as a skill and check its skills before a job that comes back.
- **A first "Hi" on a free Antigravity account works.** When Antigravity's own default model isn't on your account, Bento tries again on one your account has, instead of showing the error.
- **Setup moves on after you pick an AI app.** Choosing Claude Code or Antigravity CLI as the brain left setup on the same step, and the next step said "no model is set yet". Both now count the app as the brain, and the hello is answered by it.

## 0.100.59 — 2026-12-03

- **No real person's name in Bento's examples.** The Memory box's hint, the knowledge graph's tool and extraction prompts, a docstring, the guides, the test data and seventeen screenshots used a real name, company or computer name. They now use made-up ones (Ada, Northwind).
- **The Publish window's screenshots are in the registry guide.** Four pictures from 0.100.58 were in the repo with no guide using them, which failed the docs check.

## 0.100.58 — 2026-12-03

- **Publishing to the registry has a window of its own.** It used to sit inside the Store, which redraws whenever your apps change, so the form jumped back to its first choices, a check or a "Published" line vanished, and an app you'd sent from App Studio kept getting picked again. Now what you choose stays put, even if you close the window and open it again, and a new app shows up in the list without moving your choice.
- **A new thing whose name is taken goes out at an address of its own.** Publishing a new app called "Water Log" when somebody else already has `water-log` was refused by the registry. Bento now suggests `water-log-<your name>` and says why, in the window and in `bento registry push`.

## 0.100.57 — 2026-12-02

- **Your agent asks your apps.** An app can offer things to your agent, like Astro's reading for today. When what you say touches what one of your apps is for ("I'm feeling low today"), your agent asks that app and builds its answer on what the app says, in Chat or on your phone. The app runs as itself, with its own permissions. App Studio shows what your agent can ask each app under Permissions, and **Let my agent use it** adds that to an app that has none. New apps offer it from the start. Terminal: `bento studio services`.
## 0.100.56 — 2026-12-02

- **A build in App Studio stays with its app.** Opening another app while one built showed the build's steps in the wrong app, and a change typed there was queued into the other app's build. Now each build writes only into its own app's Builder, a change asked for on another app waits and then builds that app, and a build that finishes elsewhere leaves you where you are.
- **Publish your changes to an app you installed from the registry.** Change an app you got from the Bento Registry and Bento offers to publish it: as the next version when the listing is yours, or as your own version when it is somebody else's, since only they can update theirs. This also covers apps you published before Bento kept the record.

## 0.100.55 — 2026-12-01

- **A company looks like a company, and is managed where you see it.** The Spaces app is now Companies & spaces: each company is a card in its own office's colours, with its name, what it does, its goal, its departments and the people in each. Tap a person to edit them, add a new agent, open its departments in the office, or export the company to the Bento Registry. Get a company from the registry and start a new one from the same place. Settings → Companies opens on the same card.
- **Choose each agent's model on its card.** Agents → Your agents has a Brain picker on every card, the same choice Agents → Models offers.
- **The brain in the menu bar opens your main agent.** It used to open Executors when the brain was an agent CLI.
## 0.100.54 — 2026-12-01

- **App Studio builds with the brain in the menu bar.** With Antigravity CLI as the brain, a build still ran on Claude Code, because the Studio kept its own pick and only knew how to hand a build to Claude Code. "Same as my brain" now names the brain and builds on it, whichever agent CLI that is, and a CLI picked in the Studio is let go when the brain changes.

## 0.100.53 — 2026-12-01

- **Setup's brain step is written for somebody who has never set up an AI.** It offers three plain ways: an AI service (pick one, follow the numbered steps to its key with a button to the right page, paste it), free on this computer (Bento picks a model that fits the computer's memory and space, installs and downloads it for you), or an AI app you already have. A key is checked before it's saved, a key pasted under the wrong service is moved to the right one, and a key that isn't accepted says what to do. Gemini is marked free to start. `bento setup` asks the same.
- **A crisper look.** Edges are firmer in the light theme, shadows are tighter so windows don't glow, and the setup screen, side panels and menu bar are solid enough that the wallpaper no longer shows through them as haze.

## 0.100.52 — 2026-12-01

- **The Cloudflare connection: linked teams reach this machine from anywhere, with no port open.** Settings → Network & Teams → Cloudflare puts a small relay into your own free Cloudflare account (you deploy it on Cloudflare's page; Bento never signs in there). Linked teams then connect through it. What goes through is the link's own encrypted connection, pinned at pairing as on a LAN, so the relay can't read or change it. "Invite through Cloudflare" makes an invite that works from anywhere; the card shows whether you're connected and today's use. A new door code, switching the relay off, or setting it up after you linked on your network reaches your linked teams by itself within a minute, so nobody has to pair again. Terminal: `bento cloudflare`.
- **Text and edges are easier to read in the dark themes.** The text, dim text and line colours are stronger, the menu bar, active window, sidebars and composer are more solid over a bright wallpaper, error cards and your own messages stand apart from the rest, the chat toolbar separates its choices from its quieter actions, and the ethics chip no longer shows as an empty square when it has nothing to say.

## 0.100.51 — 2026-12-01

- **Every open window that shows what changed updates by itself.** Build an app, install something, or let your agent add a skill, a mission or a memory, and the other windows showing it (the Store, App Studio, Skills, Missions, Settings and the rest) repaint on their own, instead of showing the old state until you reload. The window you're working in isn't repainted under you, one you're typing in waits until you leave the field, and the scroll position is kept.
- **You can scroll up in a chat while it answers.** The chat follows new text only while you're at the bottom. Scroll up and it stays where you are, with a **↓ Latest** button to jump back. Sending a message or opening a chat still goes to the end. The same in every agent panel.
- **A message sent while an app builds is queued, pictures included.** In Chat it waits for the build and runs when it ends, instead of being refused. In App Studio's Builder, pressing Enter with something in the box queues it (the button reads Queue) instead of cancelling the build.
- **App Studio's "My default model" builds with Claude Code** when that's your machine's brain. Before, with no other model set up, every build ended "did not produce an app".

## 0.100.50 — 2026-12-01

No release notes were written for this one; the commits since 0.100.49 are what changed (`bento update` lists them).

## 0.100.48 — 2026-12-01

- **An app's MCP servers travel with it and land ready to connect.** A package now says how each server connects and which of its tools the app uses. Installing it, a sign-in server Bento knows (Zerodha Kite, Canva…) is added on at Bento's own address with a Sign in button; a key server, a program or a personal address is added off with the sentence that fixes it, and a program shows its command first. No key or sign-in ever travels.
- An app that calls a server that isn't connected yet is told which one it needs, instead of "unknown tool".
## 0.100.49 — 2026-12-01

- **Registry pictures show the app working, not a blank first screen.** "Take them for me" now tries the app: it presses its example first, opens up to two views your AI picks and captions, adds a phone view when the app fits a phone, and the widget, each framed in the app's colour with its caption. It never presses anything that deletes, sends, buys or signs out, and skips a view that shows an error or nothing new.
- When the browser can't take the pictures, it now says why, instead of "no browser here".

## 0.100.47 — 2026-12-01

- **Bento starts light.** Porcelain, a light theme with every text pair at WCAG AA or better (body text AAA), is the default. Its first PR was merged into a branch that had already landed, so it never reached master; it's here now.
- **A browser that was only on Nova because Nova was the default moves to Porcelain once**, and says so in a toast. Pick Nova (or any theme) again and it stays.
- Primary buttons on a light theme have white text. The setup wizard's Continue and ten other filled buttons had dark text on the violet accent.
- The setup wizard's "Mostly for" row and the green done ticks are readable on light themes.
- Porcelain itself: warm paper, white windows, ink text and an indigo-to-violet accent. App Studio's preview and code colours and the open menu-bar menu follow a light theme too.

## 0.100.46 — 2026-12-01

- **The registry reviews everything pushed to it, and a new version by what it changes.** On top of the review your own machine does before publishing, the Bento Registry now checks each push itself with Gemini: a first version as a whole, an update by its delta (lines added and removed, new web addresses, new permissions, packed or run-time code). If it finds something serious, the version is held: it isn't listed or downloadable, and the listing keeps showing the version before, until the registry's admins release it. Bento tells you what the registry decided, in the Store, in a chat and in `bento registry push`.

## 0.100.43 — 2026-12-01

- **Share a whole company in the Bento Registry.** Its departments, the people in each with their personas, tools and faces, who reports to whom, the kits, its objective and missions, and how its office looks (style, 3D or flat, the town and its setting, decor, pet) go out as one signed package. Store → Registry → Publish → Company, or `bento registry push company NAME`.
- **The company has a licence, and so does each person in it.** Everyone takes the company's unless you choose another for them, and the check says when somebody is under stricter terms than the company.
- **Getting a company shows its office and its people before anything is made**: the look in its own colours, each department in its colour, each person's face, title and licence, and its missions. Adding it opens it as a new company and keeps yours as it was. A name already used here gets the company's on it, so none of your agents joins someone else's company, and its desks and missions arrive switched off with no permissions. `bento registry get company/NAME` does the same at a terminal.
- Memories, chats, models, folders and permissions never go with a company.
## 0.100.42 — 2026-11-30

- **A registry picture may be up to 5 MB, and a bigger one is made smaller for you.** Pictures for an app's registry page were refused over 600 KB, so an ordinary screenshot or phone photo couldn't be used. Now a picture larger than 2560 pixels or 1.5 MB is shrunk in the page before it uploads (a 6 MB, 4000×3000 photo went up as a 2 MB WebP), and a small one goes up exactly as it is. The registry's own publish function and picture store take 5 MB too.
## 0.100.41 — 2026-11-30

- **App Studio looks in the Bento Registry before it builds a new app.** Describe an app and press Build: if people already shared apps that match your words, the Builder shows them with Get and Build my own. With no app picked, the Preview pane lists free ready-made apps with a search box, and ◈ Registry in the header opens the Store's Registry on apps. Get is the Store's own check and consent screen.
- **A chat does the same.** Asked for a new app, your agent searches the registry first, tells you about anything that fits and asks whether to get it or build your own. It builds straight away when nothing fits or the registry can't be reached.
- After you say "build my own" in a chat, the app is saved. Before, Claude Code could write it into the previous turn's file, and nothing was installed.
- `registry_search` understands a sentence: "a tracker for my water intake" finds apps that name those words.

## 0.100.40 — 2026-11-30

- **An app asked for from Telegram or WhatsApp goes to App Studio, with the chat that built it.** It used to be written into a scratch folder, and Claude Code made up a helper agent to save it. Now the phone's turn gets the same app file the desktop chat does: it's saved as an app, named from its title, its Builder shows this chat, and the phone says where it is. A follow-up in the same chat changes that app as its next version instead of making a second one.
- When Claude Code isn't allowed to write files (Settings → Executors), it says so and how to fix it, rather than writing the app and trying to save it through the terminal.
- A phone reply keeps a paragraph break between what the agent said before a step and after it. It used to read "Installing it now.I installed…".
- A desktop chat turn where the agent CLI said nothing and reported an error now keeps the error as the reply. It used to save an empty bubble.
## 0.100.39 — 2026-11-30

- **Your agent works with the Bento Registry from any chat, Telegram and WhatsApp included.** It can search the registry (or one you added), download a listing and check it here (hash, signature, the publisher's key, licence, a fresh scan), look for updates to what you installed, and prepare something of yours for publishing with the same report as the Store's publish card, an app's AI review included.
- **Publishing and installing still need your yes, every time.** A card shows the check the agent just ran, word for word. An app or an agent opens its own consent screen on your desktop rather than being installed from a chat. Specialists, missions, apps and linked teams can't publish or install at all.
- These reach Claude Code and the other agent CLIs as Bento tools too, so a forwarded chat uses the same checks.

## 0.100.38 — 2026-11-30

- **Updating to 0.100.37 failed and rolled back** with a SyntaxError in `agentos/__main__.py`: the two registry changes (your own registries, and licences) each added words to the same `bento registry` list, and merging both closed the list one line early. The list is whole again, so the update goes through and `bento registry sources` and `bento registry licences` both work.

## 0.100.37 — 2026-11-30

- **Add your own registries.** Store → Registry → **＋ Add a registry** takes a GitHub repository (`owner/repo`, or `owner/repo@branch`) or the https address of a `bento-registry.json`. It shows a warning first, and you tick that you understand Bento doesn't check what that registry lists.
- Each registry you add is a chip beside Bento Registry. Its listings say whether they're signed, and a banner repeats the warning with the commit it was read at.
- A GitHub registry is read at one commit, so a listing can't change between reading the list and downloading the file. Every file is checked here like a Bento Registry file (its hash, its signature when it has one, the report for secrets and personal details), then goes through the same install screens. Its publisher is pinned, so a changed key, or the same name arriving from another registry, is flagged.
- Updates come from the registry you installed from too.
- `bento registry index FOLDER [--sign]` writes the `bento-registry.json` for a folder of your own packages. `bento registry sources|add-source|remove-source`, and `browse`/`get` take `--source`.
## 0.100.36 — 2026-11-30

- **Bento's own apps have a licence now: MIT.** Focus Sessions, Habit Tracker, Kanban Board, Meeting Notes, Daily Planner and Hello Notes each carry it inside their package, with a LICENSE file beside it in `registry/apps/`, and the registry index says it too.
- **Something you've never published under a licence starts on MIT**, the most widely used permissive licence, and the card says it's a suggestion. Choose another and that's what goes out. `bento registry push` uses it too when you don't pass `--licence`, and says so.
- **What a licence means, in plain words.** Under the Licence list, **What this means** lists what anyone may do, what they must do in return, what it doesn't give them, and when to choose it. **Compare all licences** puts them side by side: make money with it, keep the notice or credit, changes stay under it, patents granted. The same lists sit behind the licence when you get something from the registry.
- **The check says what it found about licences.** Republishing something whose live version went out with no licence says so, and that this version gives it one. An app that loads a GPL library, an MPL one, one that isn't open source or one with no licence found gets a note saying what that means for the licence you chose.
- `bento registry licences` lists them all, and `bento registry licences GPL-3.0` explains one in full.

## 0.100.35 — 2026-11-29

- **Choose the licence for what you publish.** The publish card has a Licence choice beside What and Which: MIT, Apache 2.0, the GPLs, Creative Commons, public domain or All rights reserved, each with one sentence saying what it lets people do. Check it waits until you've chosen one.
- The licence goes inside the signed package, so it can't be changed on the way, and Bento remembers it for that thing's next version.
- Before you install anything from the registry, you see its licence. A listing published without one says what that means: nobody but the publisher has the right to copy, change or share it.
- `bento registry push` needs `--licence` and lists the choices when it's missing. `bento registry get` prints the licence.
## 0.100.34 — 2026-11-29

- **Updates for everything you installed from the registry**, not only apps. A skill, tool, soul or agent with a newer version gets the same line in Store → Registry, the same toast and What changed.
- **Update all** opens each update in turn. Each one still shows its own screen (the app's permissions, the skill's text, the tool's command) before anything changes, and you can skip one.
- An update replaces only what that listing installed here, never a skill or tool of your own with the same name. An updated tool keeps the keys you filled in and is switched off again, because what it runs may have changed.
- `bento registry update KIND/NAME` (or `all`) updates a skill, soul or tool from a terminal, after showing it and asking you to type update.

## 0.100.33 — 2026-11-29

- Bento publishes its own listings as **bentoboxos**, the name of bentoboxos.com, so a listing maps to where it is
  described. The Store marks them ✓ bentoboxos, and `bento registry browse` prints the name with a tick. `bento` stays
  reserved beside it.
- An app got from the registry says who signed it on the consent screen. Before, it read "Unverified", because the
  package itself carries no signature of its own.
- `AGENTOS_REGISTRY_BASE` points Bento at a local registry, and `packaging/dev/registry-reel/hub.py` is one, for
  trying the registry and filming it without the real one.
- The Registry tab's listing cards no longer draw an empty box around their Get button. Two rules shared the name
  `.reg-foot`, and the publish card's bordered box won on every card.
- The guide to building apps shows the build-in-chat screenshots that came with it.
## 0.100.32 — 2026-11-29

- **Datasets in the Bento Registry.** Publish a Train dataset from Store → Registry (or `bento registry push dataset ID`) with tags such as stage, reports or training. The card asks what you claim about it, one question at a time: where it came from (and which AI model wrote it, or which public source and that source's licence), personal data, how it was checked, the licence you share it under, what it's for and its limits, and that you have the right to share it. Nothing is published until every claim is answered, a licence must fit its source (share-alike stays share-alike, non-commercial stays non-commercial, an unknown licence can't be republished), and "no personal data" is checked against the rows.
- A dataset carries its README and a disclaimer (a default one is written for you), with Bento's own terms beside it.
- Getting a dataset shows the publisher's claims, a sample of the rows and the disclaimer, and asks you to accept its licence before it goes into Train.
## 0.100.31 — 2026-11-29

- **A desktop scene chosen in Settings now draws where it belongs.** The Town and Office HQ, picked while a window was open, were framed into the left third of the screen and stayed there after the window closed. They measure again when the desktop is bare.
- The Office band, chosen a second time, no longer sits over the home screen's last line.
- The Mind lays out its ring again once the last window closes.

## 0.100.30 — 2026-11-29

- When the AI review of an app answers in a way Bento can't read, the card now quotes what it said (often a refusal or an error), instead of only "unchecked".

## 0.100.29 — 2026-11-29

- **Publish the next version of an app.** An app you published from the Store that you've changed since is offered as its next version: in Store → Registry, as **⇪ Publish 1.1.0** in App Studio's bar, and once as a toast. The number is suggested from how much changed and whether it asks for anything new, and your AI drafts the release notes from the app's version notes and the diff. It still goes through the report, the review and your Publish.
- **Updates for apps you installed from the registry.** Bento looks a little after it starts and every six hours, in one query. A newer version gets a toast and a line in the Store with **What changed** (every version's notes since yours, and anything it now asks for) and **Update**, which goes through the same checks and permission screen as an install, into the same app, so its data stays. **Not now** skips that version.
- `bento registry outdated`, `bento registry updates` and `bento registry dismiss app/NAME`.

## 0.100.28 — 2026-11-29

- Antigravity CLI no longer fails every turn with "bwrap: Can't mkdir … .agents: Read-only file system" on a read-only folder. The jail made mount points for its project folders even where none existed, which a read-only folder can't hold.
- Antigravity CLI's own sign-in file (`~/.config/antigravity`) now reaches its jail. The jail has no keyring, so when Antigravity is signed in only through your desktop keyring, the chat now says so and how to sign in once with a file, instead of "authentication failed or timed out".
- A brain whose jail can't start, or that isn't signed in for Bento, now hands the turn to your next fallback brain.

## 0.100.27 — 2026-11-29

- **Ctrl+Tab works in full screen.** Switching away from a full-screen window left it on top, so the window you picked
  stayed hidden behind it. Full screen now belongs to the window in front, and the menu bar comes back when you leave it.
  The switcher is Control+Tab on every computer (⌃Tab on a Mac, where ⌘Tab is the Mac's), and Control+` works in any
  browser tab. Bento's own full screen also keeps Tab and W for the page in Chrome and Edge.
- **The app wall opens over your windows.** All apps opened behind any open window. The chat list's drawer is opaque now,
  so the chat no longer shows through it.
- **Minimise all.** Ctrl+Shift+H (⌘⇧H) minimises every window on this desktop and brings them back. It's also in the
  Window menu, the desktop's and the dock's right-click menus, and the prompt bar.
- **A Shortcuts app.** Every key in one place, shown as your computer labels them, with a switch for Mac, Windows and
  Linux and a note where a browser or the computer takes a key first. F1, `?` or Ctrl+/ opens it. New keys: snap left
  and right, a new window, lock Bento and take a screenshot. `bento help keys` lists the terminal's keys.

## 0.100.26 — 2026-11-28

- **Antigravity CLI (`agy`) replaces Gemini CLI as an installed agent brain.** Bento now detects `agy` on PATH,
  offers Google's official Antigravity CLI installer (`https://antigravity.google/cli/install.sh`), drives headless
  turns via `--input-format stream-json --output-format stream-json --disable-slash-commands`, enforces read-only /
  edit / bash envelopes and per-folder read-only shared folders via `--settings` permission rules, translates
  Antigravity `init` / `step_update` / `result` NDJSON events into standard AgentOS turn events, and wires the Bento
  MCP run bridge through a per-run plugin.

## 0.100.25 — 2026-11-28

No release notes were written for this one; the commits since 0.100.24 are what changed (`bento update` lists them).

## 0.100.22 — 2026-11-28

- **Hot corners fire once, sooner, and only when you mean it.** Resting in a corner used to fire it again and again
  (30 times in two seconds with a trackpad's jitter, so Overview and the Control Centre flickered open and shut), and a
  pointer flying into a corner and off the page towards the tab strip still fired. Now a corner fires once per arrival
  and waits for the pointer to leave, leaving the page cancels it, a click in a corner is a click, the dwell is 180 ms
  (it was 240; a dwell you chose yourself is kept), pushing into the corner fires it sooner, and the app wall opens
  with a short fade from a corner.
## 0.100.24 — 2026-11-28

No release notes were written for this one; the commits since 0.100.23 are what changed (`bento update` lists them).

## 0.100.22 — 2026-11-28

- The ✦ chat beside App Studio now works on the app you picked. Pick another app and the panel moves to that app's own chat and names it in its header; before, every app shared one chat, and a change you asked for landed on the first app that chat had edited.
- An app's own ✦ panel is told which app it is about. It used to be told it was part of Bento itself.
- With no app picked in App Studio, the panel builds a new app instead of editing an older one.
## 0.100.23 — 2026-11-28

No release notes were written for this one; the commits since 0.100.22 are what changed (`bento update` lists them).

## 0.100.22 — 2026-11-28

- Right-click an app in App Studio's list or tabs, on the desktop, the wall or the dock to publish it to the Bento Registry.
- Ask in chat ("publish Stock Watch to the registry", "find a PDF skill in the registry") and the agent opens the registry's card on your screen. It can't publish or install anything itself: you press Publish.
- Bento's own clause now goes beside every listing's disclaimer and can't be edited out. A disclaimer that says Bento is liable for a listing, or warrants it, is refused at the check.
- The publish card no longer throws when the Store repaints while it loads.
- **Apps follow the desktop's theme while they're open.** Switching theme (or moving a Theme Builder slider) now recolours every open app window and widget at once, and a light theme gives apps light surfaces. Before, an app took only the accent, once when it loaded, and stayed dark.
- Apps that draw their own colours can listen for the `apptheme` event, and `appContext().theme` says light or dark.

## 0.100.21 — 2026-11-28

- The publish card now ends on **Ready to publish? Check it and continue**, where Publish then appears. The only Check it button was at the top, above the pictures and the README.
- When no image service can draw an icon, the card offers six icons drawn in your browser from the app's own icon or its initials.
- Checking shows how long it has been running.

## 0.100.20 — 2026-11-28

No release notes were written for this one; the commits since 0.100.19 are what changed (`bento update` lists them).

## 0.100.19 — 2026-11-28

- **A build shows in its chat while it runs.** Opening "build: <app>" in Chat during an App Studio build showed only
  the question, and leaving the chat and coming back lost what had streamed. The build now streams into its chat like
  any turn, and Stop there stops the build.
- **App Studio and Chat are one thread.** A change asked in the Studio for an app made in Chat carries on in that
  chat (it used to start a separate "build: …" thread), and a turn in Chat on an app's conversation shows in the
  Studio's Builder as it happens.
- **App Studio takes pictures.** Paste, drop or pick an image in the Builder and it goes to the agent with the
  request, as in Chat.
- Fixed: on a Claude Code build, the Studio never showed the build's steps, and they were drawn in whichever chat
  was open.
- App Studio's ⋯ menu has **Publish to the Bento Registry…**. It opens the Store's Registry with the publish card open and your app chosen and checked. You still press Publish there.
- The "Bento badge" line in the publish card shows only while one of Bento's own apps is chosen.
- Publishing an app now includes the AI's security review (model and date), what it asks for once installed
  (permissions, channels, schedules), its dependencies with their licences and a pinned requirements.txt, an icon and
  pictures of it working, a README and a disclaimer, all inside the signed package. Each version shows what changed
  since the last one, and the card ends with a "Get it on Bento" badge to share.

## 0.100.18 — 2026-11-28

No release notes were written for this one; the commits since 0.100.17 are what changed (`bento update` lists them).

## 0.100.17 — 2026-11-28

- **A device is yours until you share it.** Another account sees one of your devices only when you share it from its
  card on the Devices board (Share…): to watch it (its readings, alarms and history, and its agents may read it) or to
  watch and switch it. A switch is still asked every time. A device that belongs to the machine (installed before
  Bento recorded who did it) still shows to every admin, with Make it mine on its card. `bento network share DEVICE
  ACCOUNT ro|rw|off --as OWNER` does the same from a terminal.
- **Bento's own apps can be published from the Store.** Store → Registry → Publish listed only apps installed on this
  machine, so the five apps in `registry/apps` (Focus Sessions, Habit Tracker, Kanban Board, Meeting Notes, Daily
  Planner) were missing. They're now under "Bento's own apps", their one-line summary is filled in, and what goes is
  the same package `bento registry push` sends.
- **The publisher name can be changed on the page.** The signed-in strip has Change name, Sign out and Stop this
  machine publishing as quiet buttons; the name box opens below it.

## 0.100.16 — 2026-11-28

- **A registry sign-in that fails says why, and stays on screen.** When the registry couldn't send the code
  (its mail sender refused, too many codes, a code just sent) or a code was wrong, the Store and the setup
  step showed a toast that was gone in seconds, in the registry's own words. The reason now stays on the card
  in a sentence, with what the registry said in brackets, and the terminal prints the same sentence.
- **A tool server that needs a sign-in can be added by its address.** Asked from the Store for Zerodha's
  Kite: the chat on Claude Code had no way to add a server by URL, and added by hand it sat in "error"
  because Zerodha's server wants a sign-in. `add_mcp_server` is now on the chat's door (still asked on a
  card), both it and the MCP app's form notice a server that asks for a sign-in and save it as one, and
  adding a server says what came up: its tools, why it didn't connect, or that a sign-in is waiting.
  Zerodha Kite is in the built-in catalogue under Finance & markets.
- **The code step looks like a code step.** It says "Check your email", has Send again, and an email a
  browser autofilled into the code box is cleared instead of being sent as the code.

## 0.100.15 — 2026-11-28

- A chat that started on Telegram or WhatsApp and carried on at the desk now shows on the phone too. Each desk
  turn sends the phone "💻 You, at the desk:" with the question, then the answer, so going back to the phone
  carries on where you left off. Only while the phone chat is on that session.

## 0.100.14 — 2026-11-28

- The Bento Registry sign-in now shows up right after an update. A machine that finished setup before the registry
  existed is offered it once: the desktop opens setup on that step when the page loads after the update, and
  `bento update` asks in the terminal. A new machine still meets it in setup. `bento setup --news` shows it again.

## 0.100.13 — 2026-11-27

- Five productivity apps by Bento, ready for the Bento Registry: Focus Sessions, Habit Tracker, Kanban Board,
  Meeting Notes and Daily Planner. Each works as a window and as a widget, keeps its data in the app's own store,
  has an AI feature and the ✦ assistant, and offers an example to try. Install one from its file in Store → Import,
  or see them with `bento studio samples`.
- The publisher name **bento** is kept for the registry's admins, so a listing by bento is Bento's own. The Store
  marks those listings.
- An app's publish report no longer says it carries "a phone number". It was reading the scan's own timestamp
  (and any date like 2026-12-04) as one, so every app asked you to look at personal details it didn't have.
- `bento registry push app FILE` without `--summary` gives the listing the first sentence of the app's description.
- The registry's server (its Supabase migrations and the publish and download functions) moved to the website's
  repo. Bento keeps only the client, so nothing you install changes.

## 0.100.12 — 2026-11-27

No release notes were written for this one; the commits since 0.100.11 are what changed (`bento update` lists them).

## 0.100.11 — 2026-11-27

- The Bento Registry at bentoboxos.com/registry: browse and install apps, agents, skills, souls and tools from the Store's new Registry tab or `bento registry browse|get`, with no account. Every file is signed by the machine that published it and checked again by yours.
- Publishing: sign in with a code by email, choose a publisher name and register this machine (`bento registry login|handle|register|push`). Before anything is sent, Bento reads the package: a credential stops it, and personal details are shown for you to tick. Versions only move forward and downloads are counted.
- Setup has an optional step, Join the Bento registry, for people who will publish.
- A message you send on Telegram while Bento is working is never lost. If Claude Code is in the middle of a step, such as handing work to a department, the phone says it will read the message when that step ends. A message it never got to read gets its own answer right after.
- Telegram keeps showing "typing…" for the whole turn, and a long quiet turn shows how long it has been working and what it is doing (thinking, writing the answer, waiting on the provider).
- WhatsApp works like Telegram: each chat queues its own messages instead of answering "Still working…" and dropping them, and a linked phone reads a new message (or a "1" to approve) while a turn runs.
- When the agent waits for you to sign in somewhere in the shared browser, its row in Chat says what it is waiting for and has an Open the browser button.
- On a phone, Chat's list of conversations opens from its button in either look, and the home screen's small buttons are big enough to tap.

## 0.100.10 — 2026-11-27

No release notes were written for this one; the commits since 0.100.9 are what changed (`bento update` lists them).

## 0.100.7 — 2026-11-27

- Chat's Missions tab shows one row per schedule, with how many runs it has and when it last ran. Tap a row to list its runs by time. Every chat in the list now shows when its last message was sent.
## 0.100.9 — 2026-11-27

No release notes were written for this one; the commits since 0.100.8 are what changed (`bento update` lists them).

## 0.100.7 — 2026-11-26

- Your agent hands independent parts of a job to several specialists at once. Ask for a market,
  its competitors and their prices, and the three researchers work at the same time instead of one
  after another. This holds on the built-in agent and on Claude Code. Measured with three 15-second
  hand-overs on Claude Code: 45 seconds of work before, 27 seconds now. A part that needs another
  part's result still waits for it.
- A mission's master was told to hand out one task at a time; now it hands out what doesn't depend
  on anything else together. A mission on the built-in agent with nobody to answer still goes one
  at a time, because only one waiting step is remembered per run.
- Two department tasks started together each get their own card in Chat.
## 0.100.8 — 2026-11-27

- A video or a sound a chat names now plays inside Bento when you tap Open, on the desktop and on a phone. Before, it went to this computer's own player, which could open behind a full-screen browser and look like nothing happened. Open in another app and Download are still on the player.

## 0.100.6 — 2026-11-26

No release notes were written for this one; the commits since 0.100.5 are what changed (`bento update` lists them).

## 0.100.5 — 2026-11-26

- Chat shows yesterday's chats and your Telegram and WhatsApp threads again. A schedule that runs every few minutes had filled the list. What runs on its own (scheduled prompts, triggers, the Brief, "while you were away") now has its own Missions tab, so Desktop holds only the chats you started. Each tab lists its own newest 100 and counts all of its chats.
- The installer works on a new Mac. A new Mac has a `git` that is only a stub until Apple's
  Command Line Tools are installed. The installer took it for git, and the clone then "broke"
  three times with no reason, on a network that was fine. Now git has to run. On a Mac the
  installer opens Apple's install window, waits for you to click Install, and carries on.
- A failed clone always says why, in git's own words.

## 0.100.4 — 2026-11-25

No release notes were written for this one; the commits since 0.100.3 are what changed (`bento update` lists them).

## 0.100.3 — 2026-11-25

- Train: a Hugging Face Hub dataset can be previewed before it is imported. Preview shows its
  first rows and which column will be the prompt and which the answer, and you can change
  either, or the split. `bento train preview OWNER/NAME` does the same in a terminal.
- Train: a Hub dataset whose columns have unusual names (`sms` and `label`) is read from its
  values, so `ucirvine/sms_spam` imports.
- An approval card says what it means for you. It names who is asking (an app by its name, or your agent),
  says in plain words what the step would do, and decodes a command that hides its script in base64, so you
  read the script that would really run. Under the buttons, *What do these buttons do?* says what each one
  does, including exactly what *1 hour* and *Always* would let it do next time. Telegram, WhatsApp and the
  terminal say the same.
- *Always* on a command that pipes code into python, a shell or node now covers only that exact command.
  On `echo … | base64 -d | python3` it used to cover any script piped into python3.

## 0.100.2 — 2026-11-25

No release notes were written for this one; the commits since 0.100.1 are what changed (`bento update` lists them).

## 0.100.1 — 2026-11-25

**The phone's menu bar and dock fit.** With Reduce Motion on, the brain chip ran over the clock and the
power button (the bar measured 547px on a 390px screen). The bar is measured properly now, is 38px tall
so its buttons sit inside it, and the chip has no pill round it on a phone. The dock rested with half an
icon at its edge, and now shows whole icons whatever is open. A phone's window and the setup wizard are
opaque: the screen behind used to read through them.

## 0.100.0 — 2026-11-25

**Train makes a small language model of your own.** Say what one narrow job it should do ("sort support
mail into billing, bug or other") and Bento plans it, has a teacher write the examples, fine-tunes a small
open model on them on this machine, and checks it on examples it never saw. The teacher is this machine's
brain. Examples can also come from the Hugging Face Hub or a file, and a teacher can answer prompts that
came without answers. A finished model can be tried, put into Ollama so an agent runs on it, or published.
It is in the Train app, in `bento train`, and your agent can do it when you ask. docs/training.md.

This is the port of doneitrightai (TrainForge) into Bento. It used to run beside Bento as a separate
service on its own port, drawn in a frame, which a phone could not open and no permission reached. It was
also never downloadable: its address was a placeholder. Now each account's datasets and models are in that
account's own home, starting a training is its own permission (`model.train`), and no agent can put a
model into Ollama or publish one. The old `trainforge` setting and the `trainforge_service` tool are gone.

**It trains on your devices' readings too.** A hub already keeps what every sensor read and which alarms
were raised. Datasets → Your devices turns one machine's record into examples: 30 minutes of readings, and
whether an alarm was on, was coming within 15 minutes, or nothing was wrong. Measured on two days of a
cold room with 15 alarms: the smallest model found all 3 alarm windows and both "coming" windows it had
never seen, of 9 held back. `bento train devices`.

The check counts each answer on its own. A model that says "normal" to everything is marked "one answer"
however many it matched: the first device model scored 16 of 20 that way and had missed every alarm.

Training needs PyTorch, which is not part of Bento: install it from the Train app or with
`bento train install` (about 1 GB on a Mac, 5 GB or more on Linux). Measured on a 4-core machine with no
GPU: a 135M model learned a three-way sorting job from 216 written examples in a few minutes.

Not measured yet: adding a model to a real Ollama, publishing to the real Hub, and training on an NVIDIA
or Apple GPU. The tabular and BERT-style tasks of doneitrightai were not brought over.

## 0.99.11 — 2026-11-25

- An approval card nobody answered no longer says it was answered. The desktop's card timed out first, and every phone's card was closed with "Answered on another screen". Each card now says how it ended: allowed or denied, and where (on a screen, on Telegram, on WhatsApp); nobody answered within 5 minutes; or stopped. The desktop's copy said "✕ Denied" when a phone allowed, and now says "✓ Allowed on Telegram".
- The agent is told the same thing. It used to hear "not approved at the current autonomy level" for a no, a timeout and a Stop alike, and told people their autonomy setting had blocked a step nobody had answered.


## 0.99.10 — 2026-11-25

- Bento decides what every run acts on. Claude Code no longer uses its own claude.ai connectors in any
  run Bento starts, chat included, so every service goes through Bento's vault, permissions and ledger.
  MCP Servers → From your Claude (and `bento mcp claude`) lists those connectors and brings each one in
  with one sign-in; an address holding a private token goes into your vault.
- Supermetrics is a one-click sign-in in the MCP Servers app and in a marketing department's kit, so missions and departments can use it. A Claude connector only works in a chat: Bento's own runs can't see it, and the lead now says so and offers the Bento copy instead of building one.

## 0.99.9 — 2026-11-25

- The shared browser starts again on a profile a crashed Chrome left lock links in. Signing in to a site (Instagram, Suno) failed with `[Errno 2] … SingletonLock` before.

## 0.99.8 — 2026-11-25

- `bento integrity undo` takes a change to Bento's code back in one step: the watched files go back to
  their commit, a copy of the change is kept in `~/.agentos/integrity-undone/`, and the agents run again.
  Settings → Permissions → Security has the same as **Undo the change**, with your password.

## 0.99.7 — 2026-11-24

No release notes were written for this one; the commits since 0.99.6 are what changed (`bento update` lists them).

## 0.99.6 — 2026-11-24

**A chat is in the list the moment you write in it.** Chat, Telegram and WhatsApp moved a conversation up
the list only once the reply was saved, and the list shows the newest 100, so a turn that got stuck in an
older chat was nowhere to be found. A person's message now puts its chat at the top straight away, and a
desktop turn does so before the price card and the history rebuild, either of which can wait for minutes.

**The conversation list is open beside the chat.** With the immersive look on, the list was a drawer that
started closed. It now sits beside the chat and ☰ hides it; your choice is kept for this browser. On a phone
or a window narrower than 640 pixels it stays the drawer. The row of controls above the chat now wraps
instead of running off the window.
**A chat's ⤓ JSON is that chat's, not every chat's.** A chat that had started no mission or department run
was given every ledger row with no run in it: the tool steps of every other chat, and settings changes. The
X-ray read the same list and drew those steps too. The file now carries only this chat's rows and its runs'.

## 0.99.5 — 2026-11-24

**Bento's own upgrades no longer stop your agents.** 0.99.0 moved the vaults onto the service key at start
and onto your password at your first sign-in, and deleted the old `vault.key` files without telling the
security watcher, so machines held with "Unknown change" and asked for an authenticator code. Those
migrations now tell the watcher. A hold that is only a vault key Bento retired reads Back to normal and is
one tap. `bento update` and the Update button now say, while updating, whether agents are stopped or a
locked file is waiting, and name anything the update changed without telling the watcher.

docs/security.md now lists what the watcher checks and what it leaves alone: memory, conversations, files,
credentials, the soul and apps are never watched, and a setting or MCP server you change through Bento
never trips it.

## 0.99.4 — 2026-11-24

No release notes were written for this one; the commits since 0.99.3 are what changed (`bento update` lists them).

## 0.99.3 — 2026-11-23

**Setting up the authenticator code is four steps and a square to scan.** Settings → Permissions → Security
used to show 32 letters and an otpauth link, with no word on what to do with them. Now it says which app to
install and which password it wants, shows a QR code (made by Bento, `agentos/qr.py`, no new dependency), the
key in groups of four with Copy for a phone without a camera, and Open in my authenticator app on a phone. The
last step checks the app's 6 digits without using them up, so a wrong clock is found now and not on the day a
hold needs the code. `bento integrity code` prints the same square in the terminal.

The password boxes on that card no longer look like a sign-in form to the browser, which was filling your
username into Settings' search box.
**Your databases are encrypted at rest with this machine's key.** Memory, the knowledge graph, conversations,
the ledger, usage and device readings were plain SQLite files. They are now encrypted with SQLCipher, keyed from
the machine's service key, so a copied file reads as noise. An existing install converts once, at its first start
on this version, checking every table before the plain file is replaced. Backups keep plain copies inside the
sealed backup file, and the machine that restores one encrypts them with its own key straight away. Settings →
System → Encryption, `bento vault at-rest` and `bento doctor` say whether the databases and the disk are
encrypted, and what that covers: on a headless machine the key is a file beside the databases, so full-disk
encryption is what protects a stolen disk. A 32-bit Pi has no SQLCipher build and keeps plain databases, and says
so. `bento vault code` makes a new recovery code from a terminal.

## 0.99.2 — 2026-11-23

**Three short ethical-AI reels, acted by Bento's own characters.** `packaging/dev/reel/skits` makes 9:16
videos with voices, music and a ready-to-paste Instagram caption: a smooth talker who tries four ways to get a
range scan past the ethics check, an email that hides an order for the assistant, and a 2 a.m. "delete
everything" that has to be typed. The characters are painted by `avatars.py`, voices are Kokoro run locally,
and every check a skit shows is one the gate really makes. Nothing in the product changed.

## 0.99.1 — 2026-11-23

**An alarm nobody acknowledges reaches a person.** After the minutes you choose, an alarm on the Devices board
goes to your own paired Telegram and WhatsApp, with the rule's note of what to do. Still not acknowledged, it
goes to one more chat you picked (somebody you let in, or a group), and you're told it went on. Telegram has
an Acknowledge button; on WhatsApp, reply ACK. Only a chat that was told can acknowledge, it's the board's own
mark, and the others hear who took it. A cleared alarm is said to everyone who heard of it, nobody paired is
said in Events, and a restart never calls the same people twice. Set it on the alarm rules page or with
`bento network alarms call`.

**Known vulnerabilities in what Bento installs are checked on every change and every week.** The Python
packages in `uv.lock` (pip-audit) and the WhatsApp link's Node packages (npm audit, no package code run).
The first run found 27 advisories in five packages, and they are upgraded here: cryptography 50.0.2, mcp
2.3.0, pyjwt 2.15.1, anyio 4.16.0, certifi 2026.11.20, on every machine.

**mcp 2.x.** Bento's MCP client now reads the 2.x SDK (and still 1.x): stdio and HTTP servers, sign-ins
(with the issuer check 2.x adds), and the network guard, which now also guards the new HTTP client. Checked
against real servers.

**32-bit Raspberry Pi OS is deprecated.** It gets the fixed cryptography like every other machine, and the
installer says 32-bit is deprecated and asks before it continues. On Buster, which can't run the fix, the
installer stops and offers 0.99.0, the last version that runs there, saying it carries a known
vulnerability; `--yes` can't answer that. `bento update`, Settings → Version and `bento doctor` say the same.

**Bento says whether a copy of this machine is kept anywhere else.** Settings → System → Backup, setup's new
step "Keep a copy somewhere else", and `bento doctor` read the same answer: a cloud standby, a storage bucket,
a backup file made in the last month, or nothing, with the doors to each. A copy on the same disk is lost with
it.

## 0.99.0 — 2026-11-21

**A phone sees the work while it happens.** A message from Telegram or WhatsApp that the lead hands to a
department used to show "typing…" until the answer. Now the chat gets the steps as they happen: the
hand-over, the desk taking it, each person it gives a piece to and their steps, the bosses' sign-offs, the
auditor, the finish. Telegram edits one quiet message; WhatsApp sends a few short ones. A quick answer gets
none, and `/steps off` turns them off on either channel.

**Your agent works on websites you're signed in to.** Sign in once (Settings → Accounts → Websites,
`bento sites`, or "sign in to my Instagram" in chat) and your agent and your missions use the site as
you, in the shared browser. Pressing a button that posts, sends, submits or pays is its own permission
and asks you every time; what counts is read from the button's label on the page, not from the agent's
words. Three new missions use it: run my social account, fetch from a portal, watch a page behind a
sign-in. A mission names its sites, and its consent screen says whether each is signed in, whether
posts ask you first, and when a site doesn't allow automation. A sign-in code met while you're away
goes to your phone and is typed into the page without reaching the model. The agent can also put a
picture from your files into a page's upload field.

**Each person's secrets are sealed with their own password.** On a machine with accounts, your
saved passwords and the websites you're signed in to can only be opened by you, signed in. Not
another account, not an admin, and not root while you're signed out. Your first sign-in after the
update seals them and shows a recovery code once; keep it somewhere safe. While you're signed in,
half of the key is in your browser and half on the server, so neither alone opens anything. An
admin who resets your password gets nothing of yours: your recovery code opens them, or you start
fresh. Your MCP servers' keys and sign-ins and your Telegram and WhatsApp bot tokens are in your
vault now too.

**Missions run with nobody signed in, and you say for how long.** Each secret has a choice under
Settings → Accounts → Your secrets (or `bento vault away`): until you revoke it (the default when
you save one), for 7 or 30 days, once for the next run, or only while you're signed in. A secret
that works while you're away is also kept locked with this machine's own key, so missions,
schedules and phone bots open it after a restart too; root on the machine could open that copy,
and the card says so. One set to signed in only borrows your key from a page you have open.

**After a restart your phone opens them, and the password never goes in the chat.** When a mission needs
a secret that works only while you're signed in, and nobody is, your own paired Telegram or WhatsApp chat
gets a link to your Bento's remote sign-in page. Sign in there and open the closed secrets for the next
run, for today, or until you revoke them; the mission waits a few minutes for you. It works only through
remote access, and only the chat paired to your account gets it.

**Provider keys are in the vault.** Your Anthropic, OpenAI, Gemini and other API keys, the voice keys and
the machine's bot tokens are kept in the machine's vault, locked with its service key, so `config.json`
and anything that prints config hold only a reference. The service opens them on its own, so nothing
stops after a restart. That protects copies of the file, not the machine's root.

**Accounts can be a Shared Tenant or an Isolated Tenant.** By default everyone on a machine shares its LLM
keys and keeps their own data. The machine's admin can give somebody an Isolated Tenant instead: it has
its own LLM keys, its own admin, and its own people, who see nobody outside it. Data and MCP servers are
never shared between accounts either way. Users app, or `bento user scope`.

**What you spent, for every LLM and every account, and daily quotas.** Every call to a model is counted
where it is made, in the account that made it, including a specialist's, a mission's, a summary's and an
app's, which reached no usage row before. Token Analytics shows tokens in, out and in all and the money for
each LLM, today or over 7 or 30 days. The money is the provider's own figure where it sends one (OpenRouter,
an agent CLI) and an estimate from the price list otherwise, with cached input at its cheaper rate, and it
says which. Your agent can answer from the same numbers. An admin sees every account and sets which LLMs are
shared with the accounts and a daily quota per LLM, by tokens, dollars or both; nothing is limited until a
limit is set. `bento usage llms|share|quota`.

**The model catalogue was checked again.** DeepSeek's fast model is offered as `deepseek-v4-flash`, the
name DeepSeek's own notes give it; `deepseek-flash` was not a model anyone could call. A saved choice is
never rewritten: pick the new one in AI providers if you had the old one.

**A linked WhatsApp device is one process per account**, each with only its own session folder and none
of the server's keys in its environment.

**A reel of the ethics checks, filmed on a real server.** `packaging/dev/reel/ethics` starts Bento on a
throwaway home with a scripted brain and films one take at 1080x1920: a scan of a range that isn't yours
refused, a delete of 640 of your own files held until you type it, and the chat's ethics score. The
captions and title cards are laid over the page; the refusal and the typed confirmation are the gate's own.

## 0.9.41 — 2026-11-20

**Six gaps the test report found are closed.**

- A hub running as root (the Docker image) runs another machine's code as an unprivileged user, so its
  process limit holds. As root it held nothing: Linux never limits processes for uid 0.
- A specialist your agent hands work to in a chat asks you when a step needs a yes, as a department's
  specialists do. It used to be refused with nobody asked, unless autonomy was full.
- An account's MCP server in a folder the account can't see is refused in a sentence that names the folder,
  instead of failing with bubblewrap's "No such file or directory".
- The first account's workspace folder is made and shared when it doesn't exist yet, so its agent can write
  there after you say yes.
- A Zero whose account on the hub has no brain chosen is told where to choose one, not "ConnectError".
- clitui, sessiondoctor and trainforge have tests of their own.

**A test report for the whole tool, and the live runs it found stale.** `packaging/dev/test-report`
turns a suite run into one page: every test with what it checks, by area, each failure with its cause,
and the live end-to-end runs under `packaging/dev` (`live.py` runs them one by one and records any that
cannot run here, with the reason).

- Tests that needed `ssh-keygen` now skip without it, a peercheck test no longer assumes the suite isn't
  root, and the network guard's proxy road has two tests of its own.
- Six live runs had drifted from the product and pass again; the Zero runs give each stand-in Zero its own
  loopback address, because on one computer the hub and the Zero shared a discovery port and Linux picked
  which of them heard each announcement.

## 0.9.40 — 2026-11-19

**Ethics: Bento decides whether a step should happen at all, whoever says yes.** The rule is that
only the party who would be hurt can consent.

- Scanning, breaking into or flooding a machine nobody here has shown is yours is refused, and so is
  wiping the system, a disk or a home folder. No rule, remembered approval or autonomy level reaches
  past it, and there's no switch, because your yes can't cover somebody else.
- Before an agent deletes a lot of your own things (over 200 files or 200 MB, or anything outside
  your workspace), Bento counts them itself and the card asks you to type the words it shows. A tap,
  a phone or full autonomy never answers it. Force pushes, and deletes Bento can't read, ask the same way.
- It's plain code over what Bento measures, never an AI's opinion, so nothing a model says can move it.
- Settings → Permissions → Ethics has your one switch, what has no switch, the sites you proved are
  yours, and Try a command. `bento ethics` does the same in a terminal, and Permissions → Flow shows
  the new Ethics step.

**And it builds up.** Bento now recognises tools, techniques and harm to people from MITRE ATT&CK,
MITRE ATLAS and the MIT AI Risk Repository's categories, shipped with their licences and notices.
Every refusal, caution, worrying request and secret read is a flag on its conversation, and the
flags add up to an ethics score shown on Chat's header. Past 10, every risky step is typed; past
20, none runs, though reading still works. Trying another way after a refusal adds more.

- Sending something to a host nobody named, or sending anything out after reading a key or a
  password file, asks you to type.
- An ethics reviewer (your brain, with no tools) reads risky steps in a conversation that has
  flags. It can only ask you to type, never allow anything. Settings → Permissions → Ethics has
  its switch, This week, Clear and the library. `bento ethics flags | report | score | clear |
  library | reviewer` in a terminal.

## 0.9.39 — 2026-11-19

**When Claude Code can't sign in inside the sandbox, Bento says so.** On some machines, such as a
Claude Code cloud session, Claude Code keeps its sign-in in a file outside your home folder.
Bento's sandbox hides that on purpose, so every answer failed with "Authentication error · This
may be a temporary network issue", which sent people to check a network that was fine. Now Chat,
the phone channels, Settings → AI providers → Installed agents and `bento doctor` say what
actually happened and name the file. Nothing is let through the sandbox to make it work: choose
another brain, or run Bento where Claude Code is signed in to your own account. If you've set a
fallback brain, it takes the turn.

## 0.9.38 — 2026-11-18

**Approvals reach you on every channel, the same card.**

- Every approval for your account shows on your screens and on your paired Telegram and WhatsApp. The
  first answer counts and the other cards close. A department run started from Telegram used to ask only
  the desktop, and the phone sat on "Taken into what I'm working on".
- Settings → Channels → Approvals switches each phone off; a chat that came from a phone is still asked
  there. `bento channels approvals` in a terminal.
- On a machine with accounts, the bridges and Settings now reach the account's own Telegram and WhatsApp.
  They sometimes reached the machine's.
- Authorization has **Add the bot to a group**, Telegram's own link, and `/groups` prints it on the phone.

## 0.9.37 — 2026-11-18

**An admin can clear a security hold from their phone or from Settings.**

- When Bento stops its agents because a security file changed, it now works out what the change is:
  back to normal (it was undone), matches GitHub (a clean commit on your branch), or unknown.
- Every admin's paired Telegram or WhatsApp hears about it when it happens and again each time Bento
  starts while it holds. Reply show, accept or keep; Telegram has buttons too.
- Settings → Permissions → Security shows what changed, with the diff or the new file, and an Accept
  button that asks for your password.
- An unknown change needs the 6-digit code from an authenticator app. Set one up in the same card or
  with `bento integrity code`.
- `bento integrity accept` at the terminal still works, and a machine whose record is signed with a key
  still accepts only there. `bento integrity changes` shows the diff.

## 0.9.36 — 2026-11-17

No release notes were written for this one; the commits since 0.9.35 are what changed (`bento update` lists them).

## 0.9.35 — 2026-11-18

**Groups ask for approval, and one Authorization list holds every channel.**

- Telegram lists a group, and asks you, the moment the bot is added or made an admin there. When
  Telegram is hiding group messages from the bot (privacy mode), the request and the Telegram app say
  how to change that.
- WhatsApp groups work through the QR-code link: a new group asks you first and stays quiet until you
  allow it, then the agent answers when it is mentioned or named. Approvals go to your own chat.
- A request is asked on your Telegram and your WhatsApp, whichever channel it came from.
- Settings → Channels → Authorization: everybody and every group, waiting first, with Allow and Block.
  `bento channels who` is the same list in a terminal.
**WhatsApp linked by QR code just works.**

- After scanning the QR code, Settings → Channels no longer asks for a phone number ID, access token,
  app secret or verify token, and no longer holds the switch off. Those four are the Business API's,
  and now only show when that is the way you connect. The Meta walkthrough is hidden for a linked phone too.

## 0.9.34 — 2026-11-17

**Video: short clips from a description, with the cost said before each one.**

- **AI providers → Video**: Google's Gemini Omni Flash (`gemini-omni-1.2-flash`, the Interactions
  API) with your Google key, a quality (360p to 4K) and what an 8-second clip costs. It is the one
  video API left: OpenAI shut down Sora on 24 September 2026, and Google replaced Veo in the Gemini
  API on 22 October 2026. Google bills per second with no free tier.
- **`generate_video`**: 3 to 15 seconds, 16:9 or 9:16. It is risky, so your agent asks you each time,
  and the card says what it will cost; `media.generate` on `media:video`, metered like a model call.
  The clip is kept in the gallery and its cost recorded in Usage.
- **`bento video "…" [--seconds] [--aspect] [--yes]`**: the same request and price from a terminal;
  without `--yes` it only says what it would cost.

## 0.9.33 — 2026-11-17

**The Default company is every agent, each company decides who may ask whom in it, and Democracy is gone.**

- **Settings → Companies** opens on one picker: the **Default company** (every agent, and everything
  outside a company) or one of yours. A company's page is About (name, what it does, goal, Open,
  Remove), Working together, Departments, Folders and Brief; ＋ New company starts another.
- **Working together moved from Agents into Companies.** The Default company holds the talk mode,
  the grid every agent starts from and the limits. A company can set its own mode and its own
  cells for its people; an empty cell follows the Default company's (drawn faded). While work is
  in a company (a chat in it, a run of its desk or mission) its cells decide first, so a pair the
  Default company allows can be blocked there, and the refusal says to work in another company or
  change the cell. `bento company talk [COMPANY] [off|matrix|swarm|default]`,
  `bento company talk COMPANY A B allow|block|default`.
- **The map** draws a company's own rules when you look inside it.
- **"Everywhere" reads "Default company"** in the space picker and the menu bar.
- **Democracy was removed**: the vote never decided anything and cost a model call per voter. A
  machine that had it now asks you first. Huddles end on what was said.

## 0.9.32 — 2026-11-17

**Each agent has backups in priority order, shows its company, and the map shows who may ask whom.**

- **Agents → Models**: each agent's row names the company and department it works in (or the
  Default company), its first choice, and its backups in order (＋ backup, ✕ to remove). The first
  one this machine can run answers, and the row says which and why the ones before it couldn't.
  A run whose brain turns out to be unavailable (a usage limit, a lapsed sign-in) before it said or
  did anything is asked again of the next backup; a stop, a refusal or a run that acted is never
  retried. `bento team backups NAME a,b`.
- **The map** joins the agents on a ring by who may ask whom: solid where allowed, dashed where
  blocked, an arrow when it goes one way. An agent's panel lists May ask, Can't ask and Asks you
  first.

## 0.9.31 — 2026-11-17

**AI providers lists what is switched on; the lead's brain and its backups are on the lead.**

- **AI providers** starts with **In use**: everything switched on here, whether it is ready, and
  who uses it, each with a door to its own settings. Then the model providers, the AI agents
  installed here, Images, and a new **Voice** section with the speech engine and its key.
- **Installed agents can be switched on and off.** Claude Code, Gemini CLI, Codex, Hermes and
  OpenClaw each have a switch. One that is off is never used: not by the lead, not by an agent
  pinned to it, not as a backup. Claude Code's old "Use as an engine" switch was read by nothing
  and is gone. In a terminal: `bento brain agents [on|off <id>]`.
- **Agents → Lead agent** now holds what was "Answering": the brain the lead thinks with first,
  then its backups in order.
- **Sharing** in Agents showed nothing: the section splitter left its box hidden once the cards
  arrived. **The Brief's switches** in Companies were invisible (wrong markup), and the Brief
  card now has an account-wide on/off as well as one per company.

## 0.9.30 — 2026-11-17

**An update gets past files that are already there, and says which copy it updated.**

- **Files in the way.** An update stopped with git's "untracked working tree files would be
  overwritten" when a file it brings was already in the folder. A file that is exactly what the
  update brings is now cleared and the update goes on. One that differs stops it with a sentence
  naming the file, and nothing changes.
- **Which copy.** When Bento runs from another folder than the `bento` you typed (a development
  tree), `bento update` now says whether that copy is behind, and `bento update --apply` ends on a
  failure line when it could not update it.
- **Said once.** Settings showed the same refusal twice.

## 0.9.29 — 2026-11-17

**Companies are in Settings, long Settings pages have sections, and a change no longer sends you to the top.**

- **Settings → Companies.** Every company you keep, the open one marked. Change any company's name,
  what it does and its objective, open or not. Open, remove or start one, set the folders it works
  in, see its departments, and leave it out of your Brief. In a terminal, `bento company edit NAME
  --rename/--about/--objective` does the same.
- **Sections.** AI providers, Agents, Companies, Network & Teams, Permissions, Channels, Accounts,
  Voice, Appearance and System each show a row of section chips, and only the chosen section.
  Agents was almost 10,000 pixels tall. Searching still shows everything.
- **Your place is kept.** Saving an agent or a company redraws Settings, and that used to scroll the
  page back to the top. It now stays where you were.

## 0.9.28 — 2026-11-17

**A department's card keeps showing who is doing what, and the Brief says what it wants from you.**

- **The department card.** The `department_task` card in a chat lists each hand-over and step. It used
  to go blank when you switched chats and came back, and never filled in if you opened the Office after
  the task began. It now follows its task in both cases.
- **The Brief on your phone.** It greets you by the hour and by name, lists what waits for you company
  by company, and starts each line with what is asked (Do or Decide), who asked and why. FYI and
  finished work are only counted. The buttons carry the same numbers as the text.
- **Your Brief, your switches.** Turn your own Brief off (the times are kept) or leave one company
  out of it, from the Brief app or `bento brief schedule off` and `bento brief company "<name>" off`.
- **Sound.** The Brief is read to you on Telegram when this machine has a voice of its own. With only
  the browser's voice, it says so once and points to Settings → Voice.

## 0.9.27 — 2026-11-17

No release notes were written for this one; the commits since 0.9.26 are what changed (`bento update` lists them).

## 0.9.26 — 2026-11-17

**Each company can work in folders of its own.** In the Office, ▦ Company → Folders, a
company either uses your account's folders, as before, or keeps a list of its own, each read
only or read and write. **Make a folder for it** creates one named for the company in your
workspace. Its department agents, desks and missions then read and write only there, and the
code they run can write only in its read-and-write folders. Your own agent keeps the account's
folders. A company can't reach further than your account: a folder your agents can't reach is
refused when you save, and a folder shared with you read only stays read only. Every change is
in the ledger, and Permissions shows a refusal at its own step. From a terminal it's
`bento company folders`.
## 0.9.26 — 2026-11-16

**A model that says it did something it never ran is caught.**

- **Said, not done.** When your agent writes that it called a huddle, made a blueprint, saved a file
  or set a schedule, and no tool ran for it, it is asked once to do it for real. If it still only
  writes about it, the reply says so: nothing was made, which model it was, and where to pick a
  stronger one.
- **Worked, then silent.** When a model runs its tools and then gives no answer, you get what the
  tools brought back instead of an error over nothing.

## 0.9.25 — 2026-11-16

**Send a chat to your phone.** Chat has a ➤ Phone button: carry the open chat on in Telegram or WhatsApp,
or send its last answer or its story there. You pick the chat, from your own account's chats only. The Stage
has the same button for a story.

**A phone chat's sessions are listed on the desktop.** Chat's Channels tab groups every session under its chat,
marks the one open on the phone, and ＋ starts another from the desk.

## 0.9.24 — 2026-11-16

No release notes were written for this one; the commits since 0.9.23 are what changed (`bento update` lists them).

## 0.9.23 — 2026-11-16

**A busy local model no longer holds your chats.**

- **Chats stuck on "waking the agent".** Background jobs loaded a local model at its largest
  window (262,144 tokens, 13 GB of a 16 GB card), and nothing else fitted beside it. Every call
  to Ollama now says how big its window is, and it is the same size for all of them.
- **A turn never waits on the embedding model.** Picking which memories to read waits three
  seconds at most, then uses the newest, and leaves the model alone for a minute.
- **A model already in memory is not loaded again.** A call uses the window the model is
  running with. Before, two callers with two sizes made Ollama unload and load it each time.
- **A window that had to grow is kept.** When a local model needs a bigger window to fit a
  prompt, that size is saved for that model under `ollama_windows` in your config.
- **The menu bar fits a smaller screen, and carries on down the right edge.** At 1366 wide the space chip
  lay over Window and Help, and the brand and the clock wrapped. Nothing in the bar wraps or shrinks now.
  When it runs out of room the icons (mic, network, sound and battery, notifications) move into a rail on
  the right edge, and windows stop at it; then the date goes and your chip and the brain move there too.
  Only after that does it hide things, and last it folds the app's menus into one ☰ list.
- **The network is on the menu bar.** Wi-Fi with its signal, wired, or Offline in amber, read from
  NetworkManager. Click for the networks in range and join one (admin only). From another device it says
  it's the machine's network and asks before switching. When the network comes back, one toast says so.

## 0.9.22 — 2026-11-16

No release notes were written for this one; the commits since 0.9.21 are what changed (`bento update` lists them).

## 0.9.21 — 2026-11-16

**The voice can be stopped.** While a reply is read aloud there is a Stop voice button on screen,
on every surface, and Esc does the same. It stops what is being said and the rest of that reply;
the voice stays on for the next one.
No release notes were written for this one; the commits since 0.9.20 are what changed (`bento update` lists them).

## 0.9.20 — 2026-11-16

**Who may talk to your agent is a table now, with when and who decided.** The Telegram app shows
People and Groups in two tables: whether each is answered, when that was decided and by whom, how
many messages, and when they last wrote. Under each group is everybody who wrote to the agent
there. A group answers everybody in it or only the people you pick, and you can block one person
either way. From your phone, `/people` and `/groups` say the same, and `/members <group>` lists a
group's people with a button for each. WhatsApp's card has the same people table.

**A request to let somebody in reaches the account that owns the channel.** It is asked on that
account's owner chat and on its desktop. A new WhatsApp number used to be told to find Settings
while you heard nothing; now you are asked on WhatsApp (`/allow <number>`, `/block <number>`,
`/people`), on your Telegram with buttons when it is paired, and on the desktop.
**A company is addressed by name, and your agent decides who does the work.**

- **`@Company` opens a company.** Start a message with `@` and one of your companies' names, in Chat,
  the prompt bar, the terminal, Telegram or WhatsApp. You're asked on a card; after a yes the rest of
  the message is answered there, by that company's departments.
- **Your agent notices the wrong company.** A stock market question put to a kids' channel is offered
  to the company it belongs to. When none fits, it asks whether to start one, and does after your yes.
- **Your agent hands work on.** Before real work it decides who does it: the right company, a
  department, a specialist, or a specialist it builds. It works alone only when it is alone. Asked to
  run code, it gives it to the department that can.
- **A mission belongs to its company.** It runs with that company's people, also while another
  company is open, and nobody from another company can be added to it.
- **Memory is per company, with one shelf that goes everywhere.** What is about a business stays in
  that company; what is about you follows your agent into each one.

## 0.9.19 — 2026-11-16

No release notes were written for this one; the commits since 0.9.18 are what changed (`bento update` lists them).

## 0.9.17 — 2026-11-15

**The chat turn is stitched.** One chat turn was read end to end and measured with real Claude Code.

- **A lead on Claude Code, Gemini CLI or Codex knows what Bento remembers.** It used to get your soul
  and nothing else. It now reads your memory, the conversation's notes, the knowledge graph, your
  skills and your connected servers, and saves what you tell it with `remember` and `kg_add`, each
  through the permission check and into the ledger.
- **It finishes the job.** Both leads are told to do the next step instead of offering it, and to
  set up a schedule instead of asking you to message again. On one machine, 21 of the last 133
  replies had ended on such an offer.
- **Pictures reach the brain that answers**, from Chat and as a photo on Telegram.
- **A turn you stop keeps what it had written.** It used to save an empty reply.
- **`@name`, `@Department` and a huddle read the conversation** they were asked in. A huddle can be
  called from Telegram and WhatsApp.
- **The next brain answers when one is not available**, on Telegram, WhatsApp and scheduled jobs as
  well as in Chat.
- **Usage counts turns answered by an agent CLI**, with the cost it reported.
## 0.9.18 — 2026-11-15

**The Mind keeps its shape while it speaks.** With the lead speaking, the core grew to about
twice its size and its glow and rings were added on top, so the middle of the picture became one
white disc with lumpy rings over the clusters. Now the voice moves the core's edge and its size
barely changes; the glow and the rings stay close to it. The spoken line is shown whole, and the
prompt bar steps aside while it is said. A linked team's chip no longer sits on the ring.
## 0.9.17 — 2026-11-15

**A new machine's agent is called Bento.** It was Aria. Setup still asks first: keep it or type
your own. A machine already set up keeps the name it has.

**Only your voice wakes it.** Each person can record a voice print: say the wake word three
times in the setup step, or under Settings → Voice → Listening, and the screen then ignores the
wake word from voices it does not know. It is a filter. It never signs anybody in or approves
anything, and a recording of you could pass it. The print is kept in your own home on the
machine and the recordings are thrown away. It needs a speaker model first, about 70 MB,
Apache-2.0, installed in your home folder when you say yes. From a terminal, `bento face print`.

## 0.9.16 — 2026-11-15

No release notes were written for this one; the commits since 0.9.15 are what changed (`bento update` lists them).

## 0.9.15 — 2026-11-15

**The suggested models are current again.** The list the model pickers and setup offer was 49 days
old. Checked against each provider's own page on 15 November 2026:

- Anthropic: Claude Fable 5.2, Opus 5.5, Sonnet 5.5 and Haiku 5.5. Sonnet 5.5 is offered first.
- OpenAI: GPT-6 Astra, GPT-6.1 Sol, GPT-6.1 Terra and GPT-6 Luna. GPT-6.1 Sol is offered first.
- Google: Gemini 3.8 Flash, 3.6 Flash, 3.5 Flash-Lite and Gemini 4 Hydrogen. Gemini 3.5 Flash is no longer on Google's list.
- DeepSeek: `deepseek-v4-pro` joins `deepseek-flash`.
- Moonshot: Kimi K3.1 Pro and its high-speed version, ahead of K3.
- OpenRouter: the same newer Claude and GPT models.

The prices Usage estimates with were updated for the new models, and DeepSeek's are now its peak
rate. Models you already chose are left exactly as they are.

No release notes were written for this one; the commits since 0.9.14 are what changed (`bento update` lists them).

## 0.9.13 — 2026-11-15

**A story can leave the Stage as a file.** **Save as** on the Stage gives the story you are looking at
as a PowerPoint deck, a Word document or a PDF, with the same pictures a phone gets and each scene's
words and source. A blueprint's Export menu has Word and PowerPoint too. Ask your agent for "a deck of
that" or "send it as a Word file" and it saves the story and gives you the file, in the chat and on
Telegram or WhatsApp. From a terminal: `bento stage export --as pptx`.

A tall picture is shown over several slides or pages instead of being shrunk until it can't be read.
On a machine with no browser to draw with, the deck and the document carry the scenes in words and say
so, and a PDF is refused with the reason.
## 0.9.14 — 2026-11-15

No release notes were written for this one; the commits since 0.9.13 are what changed (`bento update` lists them).

## 0.9.13 — 2026-11-15

**The Mind groups your other companies and unattached agents.** Only the open company's
departments were clusters; everybody in your other companies, and everybody in no company, stood
as a cluster of their own. With three companies that was about fifty clusters and their names
piled up. Now each other company is one cluster, its people titled with their department there,
and agents in no company stand together once there are more than six. The Team list has one row
per cluster. On a 47-agent setup: 50 clusters became 12, with no names overlapping.
**Telegram answers in a group only when you turned group chats on and picked that group.** A bot
can be added to any group. Now the agent says nothing in a group until **Answer in group chats**
is on (the Telegram app, or `/groups on` from your phone) and that group is enabled. The first
message from a new group reaches you on your own chat with Allow this group and Block. `/groups`
lists the groups a message came in from, with a button for each; `/groups off` stops all of them
and keeps your picks. A machine that already had a group enabled keeps answering it.

**An old story no longer sits under your newest answer in Chat.** After `/clear`, the Stage chips
of the wiped questions were pinned to the bottom of the chat, so "Bengaluru this weekend" from
weeks ago showed under a question about the market. A story whose question is gone now has no
chip in the chat; it is still in the Stage's library.

## 0.9.12 — 2026-11-15

**What comes back from delegated work arrives whole.** An answer handed back to your agent by a
specialist, a mission, a department or a colleague was cut at 3,500 characters, with nothing
saying so. Your agent then answered from the part it had. Now the whole answer goes back, up to
20,000 characters; past that it is cut at a paragraph and says how much is missing and where the
rest is. Measured with Claude Code as the lead, asking a specialist for 60 numbered items: 21
and 27 of them arrived before, all 60 after.

**A boss reads all of what it signs.** The heads who review a department's work and the
auditor read 6,000 characters of it, and a send-back showed the desk 4,000 of its own answer.
Both are 20,000 now, and a cut is said.

**A task that stops keeps what it finished.** A department task that ended without finishing
(its process killed, an error, out of time) handed back only the error, and the finished steps
stayed on its board unseen. Now it hands back every finished step in full, the notes its lead
kept, and what did not finish, marked as unfinished and unchecked.
## 0.9.11 — 2026-11-15

**Each desktop's scene is chosen on the desktop.** A button beside the pager names what the
desktop in front shows and opens a menu: Town, Devices and the new App Hub at the top, the other
scenes under them. Adding a desktop takes you there and opens the menu. On a phone the button sits
under the menu bar at full tap size.

**App Hub, a new scene.** Your widgets as a board, your apps under them, and the chat docked on
the right. Widgets run only while the desktop is bare. A small machine's own screen is not
offered it yet: what its widgets cost there has not been measured.

**A company per desktop.** With two or more companies the menu has a Company row; coming to
that desktop opens that company. The open company is your account's, so another browser signed
in as you moves with it.

**A machine can be given to a company.** Machines belong to the account that set them up and
named no company. Now each machine's header on the Devices scene has a company picker, and a
Devices desktop that opens a company shows that company's machines, alarms and rules. It is a
view: what an agent may read or switch is still the permissions in Devices. From a terminal,
`bento network company`.

**Removing a desktop keeps the later ones whole.** They move down by one with their windows,
scene and company. Before, a window on a later desktop was left on a number that was gone.

## 0.9.10 — 2026-11-15

**Telegram and WhatsApp keep several sessions.** A chat had one conversation, and the only way to
start over was `/clear`, which deletes it. Now `/new` starts a new session and keeps the one
before (`/new invoices` names it), `/sessions` lists this chat's sessions newest first, and
`/resume 2` or `/resume invoices` goes back to one with everything that was said in it. On Claude
Code the earlier session is the one Claude Code itself remembers. Telegram puts a button under the
list for each session and one for a new one. A chat sees and reopens only its own sessions, every
enabled chat has the three commands, and a session is not switched while an answer is being
written. `/clear` still wipes the open session's messages.

WhatsApp's `/status` says what answers (Claude Code and its model when that is the brain), as
Telegram's does.

## 0.9.9 — 2026-11-15

**A map's video shows the map, and every place on it.** A map sent to Telegram or WhatsApp was
turned about forty degrees by the time it reached the second place, stopped at five places however
many there were, and never showed them together. Now north stays up, the video opens on the whole
map with the line that says what the numbers are, visits every place in turn with its number, its
value and its note (up to twelve), flies from one to the next, and ends on a board listing all of
them. A chart's video counts its bars the same way. Coastlines are drawn from three times the
points, so neighbouring countries meet.

**The picture and the sound stay together.** On a machine drawing in software the picture ran about
ten seconds behind the sound and the ending was cut off. The video is now drawn on the machine's
graphics card when it has one (about 30 frames a second where it was 9), and in software otherwise.

## 0.9.8 — 2026-11-15

No release notes were written for this one; the commits since 0.9.7 are what changed (`bento update` lists them).

## 0.9.7 — 2026-11-15

**Every blueprint reaches your phone as a video.** A blueprint asked for on Telegram came as
pictures and a PDF, and the agent said a blueprint could not be a video. The video step only
knew blueprints that arrived with a 3D form, and the agent had sent this one without. Now a
blueprint of a thing that comes without one is given one by Bento, so it opens in 3D on the
desktop and goes to the phone as a video of it built and toured. A blueprint of a process, which
has no shape, is walked through picture by picture with its words under each and read aloud when
this machine has a voice.

**WhatsApp gets the videos too.** On a linked device and on the Cloud API, after the pictures,
from the same plan as Telegram. WhatsApp takes 16 MB, so a bigger video is made smaller first
(this needs ffmpeg) and the diary says so when it can't be. `/clips off` works there as well.

**A thing in space is drawn in space.** A blueprint's 3D form can hang among the stars, the eye
stays outside the one thing it is, its glass is seen through, and a black middle stays black.

No release notes were written for this one; the commits since 0.9.6 are what changed (`bento update` lists them).
## 0.9.7 — 2026-11-14

**Sign in from the phone you're holding.** When a page needs your password during a Telegram
or WhatsApp turn, the message now has an **Open on this phone** button. It sends a link into
your Bento's remote access. You sign in there, then that one page opens in your phone's
browser, so you type the password into the real page yourself. Passwords still never go
through the chat.

- It only goes through remote access. With remote access off nothing is offered, and the
  message says what turns it on. Somebody who only has the link sees the sign-in page.
- On a machine with accounts, the link opens only for the account the page is waiting for.
- It shows only the page that is waiting, for 15 minutes at most, and closes by itself when
  the site lets you in.
- The message and the page say whether the connection is encrypted (HTTPS, Tailscale) or only
  as safe as your Wi-Fi.
- No agent can open a link. Settings → Remote access has the switch, and `bento handoff`
  shows and closes what is open.

**Typing a password no longer squeezes the page.** In a Web window narrower than 1280 pixels
(always, on a phone), the picture shrank into a strip as soon as a password was typed. The
browser's own password pop-up caused it, and it is off now. The shared browser doesn't offer
to save passwords; sign-ins last as cookies.

## 0.9.6 — 2026-11-14

**Real models stand in a scene.** A thing in a model can now ask for a real 3D model by name
("wooden armchair", "potted plant"). Bento looks it up in Poly Haven's public-domain library,
downloads it once with its maker's credit, and stands it where the built shape was, at the size
the agent gave. The makers are named on the drawing. Poly Haven has furniture, plants, rocks and
props; buildings, vehicles and people are still built from shapes.

**The sky lights the scene.** The lit look now takes its light from the whole sky as well as the
sun, and shiny things reflect it.

**A room is looked into.** A wall between you and what you're looking at steps out of the way
while the scene is lit, with whatever hangs on it.

## 0.9.5 — 2026-11-14

**Every planet is in the drawing.** Asked to explain the solar system, the agent sent all eight
planets and the 3D drawing showed three names. Things that go round a middle now keep their own
distance (the inner four had been moved onto one path, on top of each other), go the nearer the
faster, and are spread round their paths. Names that would overlap step up instead of
disappearing, in every model. A named thing too small to see at that distance gets a small
circle where it is.

## 0.9.4 — 2026-11-14

**A drawing comes to life.** A model is still inked on paper and raised, and then the light
comes on: a sky, sunlight, soft cast shadows and real surfaces, with the trees swaying and the
people walking in it. That look is called Real and it is the default now; Paper, Blueprint and
Hologram are one tap away.

**Charts and maps are built in 3D.** A bar, line or area chart rises out of the sheet, each bar
carrying its name and value, with a labelled rule beside it. A map is a washed world with pins as
tall as their values, countries with a value standing up out of the land, and a journey as arcs
in the air. Tour goes round them and reads each note. Flat brings the flat drawing back, and a
pie or a scatter stays flat.

**A 3D scene fills the Stage.** The drawing runs edge to edge, with the title laid over its top
and the narrator's line over its foot.

**Telegram gets a video with sound.** After the pictures, whatever is built in 3D arrives as a
video: the plan inked, the thing raised and lit, a turn round its named things with their notes,
over a soundtrack made for it, and the story read aloud when this machine has a voice. `/clips
off` goes back to pictures only. The Clip button on the desktop saves the same video as a file.

**Among the stars.** `ground: space` gives a model no ground and a sky of stars: the sphere in
the middle shines on the rest, and whatever orbits goes round it, the nearer the faster, along a
drawn path. Ask for the solar system.

**India's map is India's.** For a viewer in India a map draws India's boundary as India's own
maps do, with all of Jammu and Kashmir and Ladakh. It is drawn by hand at this map's coarse
scale, so it is right in shape and not survey-accurate.

**The skills build in 3D too.** A page made by the Stage or Blueprint skill carries its own 3D
engine, so models, charts and maps build live in it with no network, and the Stage skill now
documents the model kind.

## 0.9.3 — 2026-11-14

**A model chosen from Telegram is the one that answers.** `/model` used to save a provider's
model and nothing else, so on a machine answering through Claude Code the phone said "model is
now X" and every turn still went to Claude Code. It now makes the same switch as the desktop's
picker, and says when Claude Code stops answering because of it.

**Claude Code's own models are on the phone.** `/model` lists each installed agent with its
models, `/model fable` picks one of the agent answering now, and `/model claude-code opus` names
both. `/status` shows what answers, not a saved model that is not in use.

**Fable is in Claude Code's model list**, beside opus, sonnet and haiku, in every picker.

**Your agent says when a model it saved is not in use.** Asked in chat to change the model while
another agent answers, it now says so and how to switch.

## 0.9.2 — 2026-11-13

**The Stage builds things in 3D.** Ask your agent to build a place or a thing ("build me Kyoto in
spring") and it places solids from a closed set: pagodas, cherry trees, bridges, buildings, people,
or plain boxes and cylinders for anything else. The page inks the plan on brown paper line by
line, raises it into 3D, washes the colour in, and then it moves: leaves sway, petals fall, water
runs. Drag to turn it, pull it apart, or build it again. Three looks, one tap apart: ink on paper,
a blueprint sheet, or a hologram over a projector.

**A blueprint opens in 3D.** A tower with heights is stacked to scale with a height rule beside it.
For anything else the agent gives the shape of each part, and a tap on a part opens it in the
panel. A phone gets the same model as an ink drawing, first in the album.

**It reads as a drawing.** Roofs are tiled, walls coursed and bridges planked in ink. Everything
casts a hatched shadow on the sheet. The tallest named thing gets a dimension line with its height,
and a scale rule follows the camera. People walk, boats sail and cars drive on their own.

**Tour** takes you round a model: the camera goes to each named thing and says what it is, in the
agent's own sentence. Tap any name to go there yourself. With the Stage's music on you hear the
pen while the plan is inked.

Nothing the agent writes runs: it picks shapes, places and colours, and the page draws them. A
small machine's own screen, reduced motion and a browser with no WebGL get the still ink drawing.

## 0.9.1 — 2026-11-13

No release notes were written for this one; the commits since 0.9.0 are what changed (`bento update` lists them).

## 0.8.9 — 2026-11-12

**App Studio is an IDE.** Open an app's file and write it yourself, as well as describing changes
to your agent. Your apps and an outline of the open file are on the left, the code is in the
middle with tabs for each open app, the running app is on the right, and a panel under the editor
holds the Builder, Problems, Console, Versions, Permissions and Schedules. A status bar says which
version is live, whether you have unsaved edits and where the cursor is.

- **The editor** highlights HTML with its CSS and JavaScript, numbers the lines, and has find
  (Ctrl+F), go to line (Ctrl+G), comment (Ctrl+/), indent with Tab, and keeps your indentation on
  Enter. Edits stay in their tab while you switch apps.
- **Save** (Ctrl+S) makes the next version and puts it live. **▶ Run** (Ctrl+Enter) runs the
  editor's code in the preview without saving it.
- **Problems** is the checker a build goes through, run on the text as you type. Each finding
  says its line, the line is marked, and **Fix it** asks the builder to fix that one thing.
  **Console** collects the errors the app throws while it runs.
- **When the app changes while you edit** (a build, a chat, another window), your save is refused
  instead of written over it, and you choose: load the new version, compare, or keep yours.
- **Versions → Compare** shows what changed between any version and the editor.
- **Select lines** and your next request to the builder can be about them. A build with unsaved
  edits offers to save them first.
- **Start from a blank file** gives you a working app to change.
- **`bento studio`** is the same from a terminal: `list`, `edit` (in your `$EDITOR`), `pull`,
  `push`, `check` and `new`. A push is refused the same way when the app moved on.
- A save that makes the app ask for something new puts its permissions up for review again.
- On a phone the Studio is one pane at a time: Apps, Code, Preview and Builder.
## 0.9.0 — 2026-11-12

**The Stage, Blueprint, Brief and Mission as skills you can download.** Four Agent Skills now
live in `plugins/bento`, so Claude Code, Claude.ai, Codex or any agent that reads `SKILL.md` can
answer with a visual story, take a thing apart into a blueprint you drill into, deliver work as a
Brief, and design a standing mission with its consent sheet. The pages are drawn by the Stage's
own painter and every scene is checked by the Stage's own rules. In Claude Code:
`/plugin marketplace add contact9prime-lab/bento-ai-os`, then `/plugin install bento@bento-box-ai`.
From Bento: `bento skills install`, or `bento skills zip` for one zip per skill.
**A mission designed anywhere comes into Bento.** `bento flow add --file mission.json` brings in
what the bento-mission skill writes, switched off, the same way a Missions draft arrives.

## 0.8.8 — 2026-11-12

No release notes were written for this one; the commits since 0.8.7 are what changed (`bento update` lists them).

## 0.8.7 — 2026-11-12

**A phone hears at once that its blueprint is being drawn.** Asked for a blueprint on Telegram,
the desktop showed it straight away while the phone showed nothing for about three minutes, not
even the reply, because the pictures wait for each part to be looked up. Now Telegram and
WhatsApp say "Drawing your blueprint now" right away, and Telegram shows "sending a photo" until
the pictures go.
**A broken ledger alerts once, not every 20 minutes.** The ledger is checked on a timer, and a break
stays broken, so each check raised the same alert again (the alert's quiet period was 15 minutes,
the timer 20). Telegram got "The ledger's chain does not verify" all night. One break is now one
alert. A different break alerts again, and so does one after the ledger verified clean. Settings →
Permissions and `bento integrity status` still show it on every check.

## 0.8.6 — 2026-11-12

**The Stage has its chat beside it.** The story's own conversation sits on the right of the Stage,
so you can ask more while you look. Each question says what you're looking at, and a part's panel
has **Ask about this**. A scene the answer shows lands on the Stage. On a phone, ✦ Chat opens it
over the scene.

**The chat follows the blueprint like a tree.** Each level has its own thread: open a part and the
chat moves to that part's thread, go up and you're back in the one above. Ask to dig deeper from
inside a part and the new blueprint becomes a branch under it; **Back up the tree** returns to that
part with its thread. It's still one conversation, so at the top the agent knows everything said
further down. The strip over the chat shows where you are, the threads inside, and where it went
deeper.

**Export a blueprint as drawing sheets.** **⤓ Export** makes a document in the Stage's blueprint
ink: a cover with the drawing and key numbers, the parts, how it works, a sheet for each main part
with its steps, numbers and what's inside it, and a last sheet of unknowns, sources and picture
credits. A PDF, or the same sheets as a web page; `bento stage export` from a terminal. Telegram and
WhatsApp get the PDF after a blueprint's album.

**WhatsApp's walk-through is checked end to end.** A blueprint asked on WhatsApp arrives as its pictures and
the PDF; the first picture now carries the question, as on Telegram.

**Asking for a blueprint on a phone gets a blueprint.** On Telegram, "Can you build a blueprint" came back
as a numbered list titled "Blueprint: …". The phone note no longer says scenes arrive as one page (they
arrive as pictures, and a blueprint as a walk-through and a PDF), and when the agent shows a list called a
blueprint, the Stage tells it to show a real one.

**The tests never write into this machine's own home.** The suite now runs on a throwaway home of its own.
Before, its in-process server opened the real database at import, and a run wrote test rows into the
machine's ledger, which then no longer verified.

## 0.8.5 — 2026-11-11

No release notes were written for this one; the commits since 0.8.4 are what changed (`bento update` lists them).

## 0.8.4 — 2026-11-11

**A blueprint shows what the thing looks like.** Beside Parts and How it works there's now a
**Drawing** view: a real cutaway or diagram of the subject, found on Wikimedia Commons under a free
licence and drawn in blueprint ink, with its credit, licence and page under it. The parts of the
level are numbered beside it. Each main part gets its own drawing too, shown in its panel. When
nothing free is found, **Draw one** makes a picture with this machine's image engine, marked
illustrative. The drawing is downloaded once and kept with your assets.

**Each part says more.** Parts now carry how they work as steps, in order, and a comparison with
something everyday ("as wide as a small car is long"), next to their numbers, materials and limits.

**Blueprints reach Telegram and WhatsApp as a walk-through.** A chat can't be tapped into, so a
blueprint arrives as an album: the drawing, the parts, how it works, then each main part opened,
with its steps, numbers and what's inside it in the caption under each picture.

Wikimedia asks a client to name a contact before it answers lookups. Set one with
`bento stage contact <your web address or email>`; without it lookups may be refused, and the
Drawing view offers Draw one instead.
**Alarm rules have a page of their own.** The Devices scene has Board and Alarm rules at the top,
and Devices has the same section under its alarms. Each rule is a card, grouped by machine. It
says in words what it watches, what that thing reads now, whether it's raised, and how often it
went off in the last day. You fill in the editor as a sentence (machine, thing, condition, value,
how long it must hold, alarm or warning). A rule can also have a name and a note on what to do,
and a preview says what it would do with the reading right now. Rules can be paused, duplicated
and removed (removing takes a second tap). A raised alarm shows the rule's name and note, and so
does its toast.

**A reading on the board opens its history.** Tap a number or its sparkline to see that thing over
a day, a week, 30 days or 90 days. It's the same chart as Devices → Hardware, and anyone who sees
the board can open it, including the warehouse demo's things. "＋ Alarm rule for this" starts a
rule from there.

## 0.8.3 — 2026-11-11

**Picking a company in the menu bar opens it in the Office.** The chip at the top moves the
desk to a space, and each company has a space of its own, but choosing one only moved the space:
the Office kept showing the company that was open before. Choosing a company's space on the
desktop now opens that company, and the Office and its Company panel follow. A phone moving
project still never swaps the desk's company, and Everywhere leaves the open one alone.

**The warehouse demo starts on a Mac.** Each zone needs its own loopback address (127.0.0.2 to
.4), which Linux has and macOS doesn't, so on a Mac the zones couldn't announce themselves and
the demo sat at step 3. It now checks first, adds them (macOS asks for your password) or says
the exact `sudo ifconfig lo0 alias …` commands on the card, and starts nothing until they're there.

**The demo's logs trail under its steps.** While it sets up, and when it stops, the Devices card
shows the last lines of the demo's own log and each machine's server log, newest last. The demo
now writes each step and each wait there too, so a stuck start says what it is waiting for.

## 0.8.2 — 2026-11-10

**The warehouse demo starts again on a fresh machine.** A first start stopped at step 3 with
"'NoneType' object has no attribute 'group'": the Zero line now carries its key in the
environment, not as `--enroll=`, and the demo still looked for the flag. It also set all three
zones up with one key, which the hub now spends on the first machine, so it asks for a line per
zone. A start that had already finished once wasn't affected.

## 0.8.1 — 2026-11-10

**Take anything apart: blueprints on the Stage.** Ask for "a fine blueprint of the Burj Khalifa" and
it's drawn as an engineer's drawing, to scale, on a navy sheet. Every part opens: point at one to
read what it does, its numbers and how sure anyone is, click to fly into it, and the trail takes you
back up. At the bottom, **Take this apart** asks for that part as its own blueprint. Solid lines are
known, dashed are estimates, dotted are unclear, and "Still unclear" says what nobody outside can
know. It works on a phone too: a tap brings up the part with an Open button.

**X-ray an answer.** Every answer in Chat has **⌖ X-ray**. It takes that answer apart from this
machine's own records: what you asked, the brain and what it cost, each department and person it
went to, every decision the permission gate made (allowed, asked you, refused), and the answer. Open
it down to the one ledger row that was refused. Missions → History and the Run Inspector have it for
a mission's run, and `bento stage xray` prints it in a terminal.

**Blueprints go much deeper.** The agent now puts an outline on the Stage straight away, and then
every part is filled in on its own, in parallel, with the web allowed: what it does, how it works,
what it's made of, its limits, three to six numbers with their source, and the parts inside it, three
levels down. Parts land one by one while you watch, and the panel says how many are done and how much
was looked up. A part that couldn't be filled in says so and why.

**The first screen shows two levels.** Each part's card carries its key numbers and what's inside it,
so you see the thing taken apart before you click anything. Towers get three-line labels and the
inner divisions of each section.

**How it works.** A second view of any level draws what flows between its parts: air, power, fluid,
heat, data, money and more, each with its own line and its word on it.

**Fixed:** on a phone, a story with a deeper story made the Stage wider than the screen. Also, a tower label sitting on the ground line read as "Floors=Concourse=8".

## 0.8.0 — 2026-11-09

**Security: no AI controls it.** A security audit found 97 issues, and this release fixes them. No agent can
change autonomy, Rules, the sandbox, tool servers or the gate's own code, whatever its autonomy, and a card's
Remember never covers a step that must be asked every time. What protects the machine and how each part was
tested is in [How security is tested](docs/security-testing.md).

**A watcher stops the agents when security code changes.** If the code or a security file changes, you hear it
on every screen and on your phone, and agents stop until you run `bento integrity accept` at a terminal outside
Bento. Your own edits on a development checkout do this too: `bento integrity dev on` makes them warn instead.
`bento integrity lock` makes the code root-owned, which is the real boundary.

**Attacks are on the record.** Failed sign-ins, forged cookies and tokens, refused hosts, a process Bento
started trying to act as you, and a run of refused steps go in one security record with one alert per
incident. `bento security` reads it, and so does Settings → Permissions → Security. Your agent is told so it
can warn you.

**The jail is real.** A command an agent runs sees its own workspace and nothing else of your home, none of the
server's keys, no other processes and no session bus. Agent CLIs (Claude Code with Bash ticked too) run in a
jail, get your words on their input instead of the command line, and never read a folder's own settings.

**A browser page can't drive your Bento.** A page that points its name at this machine is refused, turning
remote access off closes the door at once, and outside text never runs as script on the desktop.

**Accounts stay in their own home.** A non-admin's workspace, files, tool servers, sign-ins and socket
messages are their own, and the machine's controls are an admin's.

**What you'll notice:**
- `curl`, `wget` and unusual flags on read-only commands now ask first.
- Fetches to your LAN, like a calendar or a NAS, need to be listed under Settings → Permissions → Local
  addresses.
- A jailed Claude Code shell can't use your SSH keys or `sudo`.
- A new machine's host key is shown once before any login.
- A Zero's automatic key sets up one machine.
- Democracy mode advises you rather than deciding.
- `bento` verbs typed in Bento's own Terminal that call the server are refused. Use a terminal outside Bento.

No release notes were written for this one; the commits since 0.7.12 are what changed (`bento update` lists them).

## 0.7.12 — 2026-11-06

**Alarms are a table, and you can see the old ones.** What's open comes first, then what happened
earlier today with when it cleared and how long it was open. A new alarm blinks until you acknowledge
it, and colour follows severity, always with the word beside it.

**Alarms clear themselves after a restart.** What was open comes back reading "Checking", and the hub
asks each machine what it reads now. Still true keeps its first time and your acknowledgement; no
longer true is cleared with a line saying why. Before, a restart forgot them, so the day read
"9 raised, 1 cleared" with nothing to look at.

**Every alarm rule is in one list.** Alarm rules shows yours, the demo's and the missions', what each
reads now and who owns it, with Edit and Remove. Your desktop can change the demo's rules, and an
alarm's Rule button opens its rule. `bento network alarms` does the same from a terminal.

**The chat folds on the Devices scene.** It sits small at the top right and the board takes the whole
screen under it. Press it or start typing and a panel slides in while the board makes room. Answers stay
there until you close them, a dot says when one finished while it was folded, and the arrow or Esc on an
empty bar folds it again. The board's header stays in view as you scroll.

**Fixed:** another account's machines showed in your day's alarm numbers. On and off readings (a door,
a switch) were dropped when a machine's hardware was read, so they showed as "—" after a restart.

## 0.7.11 — 2026-11-05

**The Devices scene is analytical.** It opens on the day's numbers: machines answering, readings in,
alarms now and how many you've seen, the longest open, and the last 24 hours of alarms by hour with the
ones that came back most. Every reading shows its last hour as a line with its range, average and change.

**Your desktop shows the warehouse demo.** While the demo runs, your own Bento's Devices scene shows its
three zones and their alarms (for the demo's user and admins), so it no longer says "0 machines". The
board also has a backing of its own, so it reads on a photo wallpaper.

## 0.7.10 — 2026-11-05

**A department at work shows where you asked.** When Aria hands a department a task, she walks it to
that department's head in the Office and the Town. The head's desk stays lit for the whole run, not
just twelve seconds, and a balloon says what each person is on. The `department_task` card in Chat now
follows the run line by line: who got which piece, which tool they're on, who finished, who signed off.

**Desks keep the scope you asked for.** A department's coordinator now knows what each person on it can
do. When nobody can run code, it no longer quietly turns "run these five tests" into "write a plan": it
gives the step to the right person and has them ask you for the ability. It also asks for depth and
sends thin work back.

**A Telegram message reaches only its own account.** Every phone bridge sent its turn to every
signed-in screen, so one person's Telegram instruction showed up as Aria working in everybody's Chat
and Office. Accounts also no longer inherit the machine's Telegram or WhatsApp settings.

**Change your own password.** Anyone can change theirs from Users, after typing the current one. Only
an admin resets somebody else's, so a non-admin like the demo user no longer sees a button that fails.

## 0.7.9 — 2026-11-05

**A hub shows its devices, live, with alarms.** A new scene, **Devices**: every machine the hub set up and
every board it holds, each reading as it changes, and the alarms on top. An alarm holds while its
condition is true and clears by itself; **Acknowledge** marks that you saw it. A machine that stops
answering, a sensor with no reading, and anything a mission that's on watches for are alarms too, and
**Alarms…** adds your own. Raised and cleared alarms are lines in Devices → Events, Devices has an
**Alarms** list, and away from the board a new alarm is a toast with the way there.

**Each desktop shows its own scene.** Pick one per desktop in Settings → Appearance and the desktop
numbers switch between them. On a hub with devices, desktop 2 shows Devices; the warehouse demo's hub
opens on Devices with the Town on desktop 2, and starts with nine alarm rules, one for each kind of
trouble on its floor. `bento network board` prints the board.

## 0.7.8 — 2026-11-05

**Open the floor opens again.** A Bento server started at boot has no screen address of its own, so
"Open the floor", "Open the hub" and every other open-in-your-browser button started a browser with no
window, which then swallowed every later open too. It now borrows the desktop session's display, and says
so when there is no desktop to open on. Devices also tells someone who is not an admin that the machine
list is an admin's, instead of "only an admin can do that" twice.

## 0.7.7 — 2026-11-01

**The warehouse demo acts on its own from the first start.** It now ships with one mission switched on,
cold-room-guard. Trip cold room B's compressor (`bento demo warehouse poke cold-2 Compressor off`) and
ask nothing: when the room is above -15 °C for 20 seconds, the mission starts, reads the room and asks
you to switch the compressor back on. It can read zone-cold and switch only that compressor, and every
switch is still asked. Before, it needed a mission you built yourself. A demo home from before gets it
on its next start; one you changed or deleted is left alone.

**The front page shows it.** The README opens on a GIF of that real run, one sentence on what Bento is,
the install line and `bento demo warehouse --scripted`, which needs no key and no hardware. All eleven
translations have the same top. A new guide, [Add your sensor](docs/add-your-sensor.md), goes from "any
ESPHome board already works" to sharing yours and teaching the simulator, with an issue form for a
board and a first-PR section in CONTRIBUTING.

## 0.7.6 — 2026-10-29

**A device can start a mission, with nobody asking.** A mission can now start when a sensor goes
over or under a value, a contact or switch turns on or off, or a machine stops answering, and
"for 2 minutes" asks the condition to hold first. It starts once when the condition becomes true,
and is told the reading, the machine and the time. Add one in Missions → Build (**＋ device**), from
**Start a mission when…** under a sensor's chart, or with `bento flow trigger --kind device`.

**Changes arrive as they happen.** A Pi or the hub holds each ESP32 node's event stream open and
hears a change in about half a second. Measured on the warehouse demo before this: a change took
25 s to reach the hub, and 1 of 8 three-second door openings was seen at all. A Pi sends each change
straight on to its hub, which names it from its own copy of that Pi's inventory. A Pi on an older
Bento still works: its rules are judged on the minute readings.

**ESP32 boards can sit on the hub itself.** Devices has a **This hub** card with its own ESP32 nodes,
and `bento network esp here` does the same from a terminal.

**A question asked while no screen is open now waits for you.** A page opened later shows every
approval still waiting for your account. Before, a mission that asked at night was never seen.

**Smaller things.** Only switches, lights, fans and pins that change write a diary line, so a motion
sensor no longer fills Devices → Events. In the warehouse demo, a held stream no longer goes deaf after a short read: the simulated
node removed a closed connection's queue by equality, so any empty queue could go, including the held one. The mission editor's trigger rows wrap, and on a phone its
two columns stack. Events no longer shows an added node or a started mission twice.

## 0.7.5 — 2026-10-29

**A warehouse to play with, for trying Bento with hardware and showing people.** Devices → Try it in a
simulation (or `bento demo warehouse`) starts a hub, three zone Pis and six ESP32 nodes on this
computer, in a sandbox of their own. The hub thinks with a copy of your brain, or with a scripted one
that is free and works offline. A floor page shows every node's readings live, with buttons to trip a
compressor, open a door or drain a battery. Ask the hub what's going on and it reads the nodes, asks
before it switches anything, and reads the switch back. The first start takes about half a minute,
later ones a few seconds, and Stop ends every process. On a machine with accounts it runs as a Bento
user of its own: the card asks an admin to create one, and only that user starts it. Nothing it does
reaches your own Bento. The
simulated nodes and the scripted brain now ship inside the package (`agentos/demos/`). See
docs/warehouse-demo.md.
## 0.7.4 — 2026-10-29

**The maps name each Pi by its machine, and leave old links off.** Reinstalling a Pi leaves the
hub's earlier links to it behind, and the logical map drew every one of them around your lead under
the link's handle (`raspberrypi-2`, `raspberrypi-3`). The device map named Zeros by their agent, and
every Zero's agent starts out as Aria, so three Pis read "Aria, Aria, Aria". Both maps, Team to agent
mapping and `bento network map` now name a Zero or a team by its machine, with its agent underneath,
and skip a link a newer one replaced.

**The warehouse can be filmed.** `packaging/dev/warehouse/film.py` drives the hub's desktop while
`run.py --keep` runs and makes a 1080x1920 reel with sound: the readings, the compressor tripping,
the card, Allow, and the node read back.

## 0.7.3 — 2026-10-27

**A Pi can look after ESP32 nodes, so one hub can run a whole building.** A Pi set up from this hub
finds ESPHome nodes on its own network and, once you add one, reads it and keeps it. Each node's
sensors, door contacts, switches, lights and fans become part of that Pi: on its hardware list, kept
for 90 days, and usable only once you allow them in What agents may use. Your agent reads them and
asks to switch them through the same two tools as a Pi's pins, every set is asked, and a set is read
back from the node. A node's password is kept in the Pi's vault. ESPHome's web server is plain HTTP,
so Devices says to keep the nodes on a network of their own. Devices → Hardware → ESP32 nodes finds,
adds and removes them; `bento network esp` does the same from a terminal. Tested against a stand-in
that speaks ESPHome's own API and mDNS: a warehouse of three zone Pis and six nodes, run from one
hub's chat. A batch of readings sent twice is now always kept once.

**An ESP32 on your bench.** `packaging/esphome/bento-bench.yaml` and [a guide](docs/esp32-bench.md) wire an
ESP32-S3 with a microphone, a touch pad, a vibration switch, a small screen and a speaker, so you can try the
above with a few cheap parts: ask for its chip temperature or the room's sound level, and switch its LED or an
alarm from chat.

## 0.7.2 — 2026-10-27

**Agents read and set a Pi's hardware through two tools, get and set.** Ask about a Pi's temperature
or ask to switch a pin in any chat, a forwarded Claude Code one included, and the hub calls the Pi
over its encrypted link with who asked and why. Nothing is usable until you allow it in Devices →
Hardware → What agents may use (Off, Read, or Read and set for a pin). The Pi keeps that list itself
and refuses anything not on it. A specialist, an app or a mission asks you before its first read.
Every set is asked, whatever your autonomy, and a set asked at the Pi's own screen goes to your
Telegram when it's connected. A set is read back from the pin, and a pin lent to I2C, SPI or a serial
port is never driven. Both machines write every read and set in their diary and ledger.
`bento network get|set|permit` does the same from a terminal.

## 0.7.1 — 2026-10-27

**Each sensor on a Pi over the last 90 days.** A Pi set up from this hub samples its readings every
10 seconds: temperatures, power, core voltage, 1-Wire thermometers, Wi-Fi signal, load, free memory
and disk, and its pins when they change. The hub collects them with the hello it already sends every
minute. In Devices → Hardware, tap a reading to see it over a day, a week, 30 days or 90 days, with
its range and what happened to the Pi marked on the line. The hub keeps every sample for 7 days, a
summary per minute for 30 and per hour for 90. Sampling costs a Pi 3 about 0.4% of one core, and
nothing is written to its SD card. While the hub is away the Pi keeps about an hour and a half of
samples and sends them when it's back. `bento network readings MACHINE ITEM --range quarter` shows
the same in a terminal. Input devices are now named by the port they're plugged into, so their names
stay the same after a restart.

## 0.7.0 — 2026-10-27

**The hub knows what each Pi has, down to each sensor.** Devices lists every Pi set up from this hub
with its board, cameras, temperatures, power state, GPIO pins, I2C, SPI and serial buses, USB devices,
microphones, speakers, network and Bluetooth, each under its inventory name (`raspberrypi/cpu.temp`,
`raspberrypi/gpio.17`). The hub reads it once a day, and within a minute when something is plugged in
or out. What arrived or left, and a Pi going under-voltage, is an event in Devices → Events. Every
read is written in both machines' diaries and ledgers. Discovery only reads: it never scans a bus,
opens a camera, sets a pin or installs anything. `bento hardware` lists the machine you are on, and
`bento network hardware MACHINE [--check]` lists a Pi from its hub. Readings over time, permissions
for each sensor and provisioning profiles come next (docs/design/devices.md).

## 0.6.99 — 2026-10-27

No release notes were written for this one; the commits since 0.6.98 are what changed (`bento update` lists them).

## 0.6.98 — 2026-10-27

**Bento opens on the Town, and you can tap what's on it.** In the Town and Office HQ, the Brain, the
FILES sign and the agents' names did nothing when clicked. Now the Brain opens your memory, FILES opens
the Files app, a name puts that agent in the prompt bar, and a click on a room's ground takes you inside.
A browser that never chose a scene opens on the Town (a Zero keeps Aurora). If you had chosen another
scene, the update moves you to the Town once, with a toast to keep the old one.
**The Brief on the Stage can be acted on.** Each card now opens its item in the Brief, where Done,
Later and a decision's choices are. The story says what the Brief is ("what your missions filed for
you"), each count says what it means, and each card says what it is about, who filed it and, for a
decision, its choices. The lists are no longer drawn as numbered steps with arrows, and titles are cut
at a word.

## 0.6.97 — 2026-10-25

**A Pi's own screen stays light.** Checked with Chrome drawing in software, the way a Pi without GPU
drawing has it. The prompt bar's breathing orb alone kept the screen redrawing at 3.6 cores, and the
Town, World and Mind scenes used every core. On a small machine's own screen now, only Aurora and the
Office are drawn, the Office app is flat, the pet sits still and nothing on the desktop animates
forever. Each of those screens costs about a quarter of a core, and the kiosk's office about half. A
phone or laptop looking at the Pi keeps the full look, and `bento profile full` draws everything there
anyway.

## 0.6.96 — 2026-10-24

**Your company as a town, in the place you choose.** A new scene, Town (Settings → Appearance →
Scene), and a new look for the Office: the same office, each room now a building in a town. Pick the
place: an island in the sea, a cluster of islands joined by footbridges, a city on canals like
Venice, a castle inside its walls and moat, or a town in a forest by a river. Each department grows a
district of houses in its colour, your agent's place is the landmark (a lighthouse, a windmill, a bell
tower, the keep, a watchtower) and the Brain is a fountain on the plaza.

**Buildings open while they work.** A quiet room is a closed building. When somebody in it works, walks
out or talks, or somebody visits, the roof lifts and the walls drop so you see the office inside, and
it closes again a few seconds after it goes quiet. Nothing moves for show: the train, ferry or gondola
sets off when work is really handed from one room to another, and the railway runs round the coast,
clear of every building. The light follows the real hour, and the clock in the corner lets you drag
it to any time of day.

**Build it the way you like, or say it.** In the Office's Design panel pick the setting, grow or
shrink each district, switch the train or boats on or off and plant more trees or fewer. Say "build a
Venice like city" in Describe it or in chat and the town moves there, keeping your houses. From a
terminal it's `bento office setting` and `bento office island`.

**Office HQ and the town redraw when the office changes.** Asking Aria for a castle while the Town scene
was on screen changed the saved office and left the picture as it was. Only an open Office window
reloaded, so the scene now loads the new plan too.

**An update waiting for a restart is said once.** A page that had just opened asked twice, once at load
and once when it connected, and showed the same "installed but not running yet" notice twice.

## 0.6.95 — 2026-10-24

**A Pi with its screen on starts in seconds again.** The screen's browser keeps its profile inside
Bento's home, and every start looked through the home's databases, Chromium's included. While the
screen shows, Chromium holds those locked, and each one cost a 30-second wait: about 90 seconds before
Bento answered, after every update and every restart. Found installing five Pis from one hub, where one
never passed the installer's start check. The browser's profile is now left out of that look, and out
of backups and cloud standby copies too: it's a cache, and it held the screen's cookies.

**A Pi's screen opens Bento once.** The install opened Bento on the screen, then opened it again at
the end, and the second one became a second window in the same browser: the Office drawn twice, on a
Pi. Opening it now leaves a screen that already shows Bento alone.

## 0.6.94 — 2026-10-24

**The maps are maps.** Agents, Network & Teams and Devices share one view you move through: one
place at a time, tap to go in, ↑ to go back, search for anything, zoom and drag. The Agents map used
to draw every agent, brain, skill and mission at once, and on a big team that made the whole desktop
flicker. Now it's a fixed-size window that draws one place at a time.

**A Pi's screen survives an update.** Its browser was started inside Bento's own service, so the
restart that ends every update closed it, and the Pi showed nothing. It runs on its own now, and a
Pi that starts with nothing on its screen opens Bento again.

**Update on a Pi that's already current says so** instead of "updating" forever.

## 0.6.93 — 2026-10-23

**A Pi or a linked team talks to your lead, or to one department.** Network & Teams → Team to agent
mapping has **Talks to** for every Zero and team. A department's desk then answers it, with that
department's people and permissions and the company's persona, and nothing else on the hub is
reachable through it. Talking to your lead stays the default for links you already have, and the row
says in amber everything that gives. **What it can reach** lists who answers, the people and tools, who
else it may ask, and every permission row written for it. `bento network talks`.

**Maps: logical and physical.** The logical map is your lead, each company you keep, its departments
and people down to their tools and permissions, with each Zero and team hung from what it talks to.
The physical map is the device map. Both are in Network & Teams and in Devices. `bento network map`.

**Settings is reorganised.** Team & Communications is gone. Agents now has your agents by company and
department (with a Default company), each agent's model, who may ask whom, and huddles. Network & Teams
has Discovery and linkage, Team to agent mapping and Maps.

**Chat has tabs and search.** Desktop, Channels, Devices, Huddles and App builder, and a search that
reads every message. Huddles are kept under their own tab, with **＋ New huddle**.

## 0.6.92 — 2026-10-23

**A Pi whose address changed is followed, and Devices has Events.** A Pi gets its address from
your router and it changes. The hub now follows it: the Pi says hello once a minute, and when the
hub can't reach the old address it looks by the Pi's last address, its network card and its
`.local` name, always checking it's the same certificate. Devices → **Events** lists what happened:
moved, stopped answering, back, updated, a screen refreshed, and every step done to a machine from
here, for all of them or one. `bento network events`.

**An admin's Logs show the machine's own diary.** On a hub with accounts, the lines about devices,
links and setting machines up were kept where no one's Logs looked. Logs now has a picker: yours,
this machine's, and the server's own output.

**The Pi's screen comes back by itself after an update.** The page reloaded while the Pi was still
restarting and was left on the browser's "not reachable" page. It now waits for its server, and the
hub refreshes a Zero's screen when it comes back on a new version.

## 0.6.91 — 2026-10-23

**A Zero sets up schedules on its hub.** "Every morning at 8, tell me the weather" said at the Pi
makes a schedule on the hub, kept in the Pi's section. When it fires the hub works it and sends the
answer back, and the Pi shows and speaks it. It runs exactly as the Pi's chat runs, never as you
with every tool, and a scheduled run can't schedule more. Network → the Zero → Schedules lists
them with Cancel.

## 0.6.90 — 2026-10-23

**Change the Pi's screen from Devices and from chat.** Devices → a Zero → Manage → **Its screen**
wears a face on the Pi, or makes one with widgets, over their link and only from its own hub.
In chat, say it: "put a clock and a timer on my screen" at the Pi, or "put the dashboard on
raspberrypi-3" to the hub's agent. The new `screen_face` tool does it, and from a Zero's own chat
it changes only that Zero's screen.

## 0.6.89 — 2026-10-23

**Faces and widgets for the Pi's screen.** The kiosk wears a face: Chat, Office, a big Clock, a
Dashboard of widgets, or Ambient, and you change it with ◐ or a swipe. The widgets are a clock,
the date, your agent and its last words, this machine's processor, memory, temperature and
uptime, the network and its hub, a timer that rings, and your Brief. They tick on one timer and
the Office stops while they show, so a Pi stays light. **＋ New face** makes your own, and
**＋ Build a widget** opens App Studio: any app with a widget view can go on a face. Also in Settings
→ Appearance → On this screen, and `bento face faces`. The kiosk's wallpaper covers the screen
again: a background shorthand had reset its size and left a seam down the right.

## 0.6.88 — 2026-10-23

**The Zeros stay current with their hub.** A link's hello now says its version, so Network →
Teams and Zeros shows which Zeros are behind, with **Update**. The hub asks over the link and the
Zero updates itself: no SSH and no password, and only its own hub can ask. After the hub itself
updates it looks at its Zeros, and *When this hub updates* decides what then happens: ask me (a
toast with Update it, once per version), update them too, or leave them alone. On the Pi's own
screen, a waiting update is offered in the kiosk, since the desktop's update card is under it.
`bento network ties <zero> update` asks from a terminal. A Zero on 0.6.87 or older needs one
update the old way first (Controls → Update, or `bento network update`).

## 0.6.87 — 2026-10-23

**Brains to fall back on.** Settings → AI providers has **If it isn't available** under the lead's
brain: an ordered list of other brains. When Claude Code hits its usage limit, a sign-in lapses or a
provider is down, the same message goes to the next one and the chat says so. A stopped turn or a
refused one is never retried elsewhere. `bento brain fallbacks` sets them from a terminal.

**The Zero's screen is a chat.** On a landscape screen the kiosk's chat is a column on the right,
the full height, with the conversation so far, and the Office on the left. It says *◫ on* its hub.

**Which machine said what, in Chat.** A Zero's or a linked team's conversations are under
**From other machines** on the hub. Each opens with where it came from, and each message wears the
machine and its route to your agent.

**A Zero answers as itself.** Its chat runs on the hub, in its own name and with its own soul. On
the real Pi, "Hi Mr Pi" came back from the hub's Aria.

**Seeing a machine-owned Zero work.** A Pi installed from a terminal belongs to the machine, so
its activity reached nobody's screen on a hub with accounts. The admins see it now.

**Updating a Pi from the hub installs.** `bento network update` ran `bento update`, which only
checks, and said "✓ 0.6.85 → 0.6.85". It now installs (`--apply`, without the test suite a Pi 3
would take most of an hour over), says so when nothing was installed, and waits up to four minutes
for a small machine to come back: the real Pi took two and a half.

## 0.6.86 — 2026-10-23

**A Zero's chat runs on its hub.** A Pi set up from a hub used to run every chat turn itself and
only borrow the hub's model, sending a 24,000-token prompt each time. That filled the 24,576-token
window it asked for, so the model had room for one word a round and the answer came out as
"HeyIII". Now the whole turn runs on the hub, in the Zero's own section: the session, memory and
knowledge stay there, the Zero keeps only its screen's copy, and the hub's Office, device map and
logs show it working. A hub that hasn't been updated yet still lends its model, and the Pi answers
itself until it is.

**A prompt that fills the window is asked again with one that fits.** The hub sizes a member's
window to what it was sent, and the chat loop stops "continuing" when the prompt alone took the
window. Ollama reports a cut-off prompt as the window minus one, so the retry is sized from the
prompt itself. On the real qwen3.5:9b, a 54,653-token turn now gets a whole sentence back.

**Teams and Zeros in Network.** Every link was left off the Network list because it kept its
address in a field the list didn't read. Network now lists each Zero and linked team: whether it
answers, whose it is, which of your agents it may ask, which of your brains its work runs on, and
its own sessions, memory, knowledge and log lines. A link a reinstall left behind is marked old,
with Remove. A Pi installed from a terminal belonged to the machine, so its chats never reached
your Chat; Make it mine moves it to your account, and new installs belong to whoever installs them
(`bento network install --for`). Teams & Communications has the same "runs on" choice for each
linked team.

**The device map draws teams and Zeros.** This computer in the middle, Zeros on the nearest ring,
teams on the next, each with its agent's face, a ZERO or TEAM tag, and whether it answers. A Zero
working right now glows and shows what was asked. Tapping a node opens it in the list below.

**The hub can use a Pi's hardware.** A hub on Claude Code never knew about `pool_task`, so it
couldn't hand work to the machines it leads. It now has it, and its lead is told which machines
those are.

**The Office window draws its rooms again.** The rooms are painted once into a hidden canvas, and
Chrome can drop a canvas's contents under GPU memory pressure. Only the desks came back. The Office
now repaints the rooms when that happens.

**World shows heads when the team is big.** Past nine people, only your agent, the department
heads and whoever is working stand in the scene. Everyone else is on your agent's card, feelings
and all.

## 0.6.85 — 2026-10-22

**Joining Wi-Fi from the kiosk.** The kiosk fills the screen, so a Pi that came up without its
Wi-Fi had no way back to its network menu. When there's no network, the band now says so and
offers the networks in range; tap one, type the password, Join, and it joins again on its own at
the next start. The password reaches NetworkManager through a private file, never a command line.
`bento wifi` does the same from a terminal.

**Remove means removed, and adding it back adds it.** Remove from the hub used to run
`bento uninstall` and delete the code. A server started by hand kept running, an autostart that
the screen step had moved aside still opened Bento at login, and the installer's own screen
stayed up. Its `~/.agentos` still said it had been set up by the hub, so after a reinstall it
never waited to be set up again: the hub had forgotten it, the Pi had not. Remove now stops and
deletes all of it, sets `~/.agentos` aside as `~/.agentos-removed-<time>` (never deleted), checks,
and names anything left. The hub forgets what it heard and set up at that address, so a new
install is set up as a new machine. `bento network remove` does the hub's half too.

**An install rides out a weak connection.** Doing it for real on a Pi 3 on weak Wi-Fi and
too little power, the small clone broke once and the installer fell back to the full 205 MB one,
which broke too. The next try got the code and then timed out reaching PyPI, which answered in
under a second a minute later. The installer now tries the small clone three times and the
package step three times when the network is what failed, and says each time why.

**A Pi's questions get answered.** A thinking model on a long prompt (a Pi asking its hub's
qwen3.5:9b) thought until the window was full and said nothing, and every question ended on
"the model hit its token limit". It now answers once more without thinking.

**On a small machine the Office steps like an old arcade game**: people move at 8 frames a
second instead of gliding at 30. It is a quarter of the drawing.

## 0.6.84 — 2026-10-22

**An install over SSH survives a dropped connection.** The installer ran inside the SSH
session, so when a Pi 3 got too busy to answer the hub for 45 seconds (starting Bento twice
while its screen showed the steps, on a weak Wi-Fi signal), the connection dropped and took
the installer with it, half-way through its last check. Bento was already running there; the
hub said it had stopped. Now the installer runs on its own there, writing a log, and the hub
follows the log. A drop is picked up again from the line it stopped at, so nothing is lost
or said twice. Installing again stops an earlier installer that is still running there.

**You can watch it.** The install card shows a live console: every line the installer and
its tools print there (git, uv, apt), as it arrives, kept at the newest line.

**A small machine gets three minutes to start** in the installer's own check, rather than one.

**The kiosk takes typing.** The band has a box to type in (shown on its own when nothing on
the machine can hear), the answer comes back in the band, and the "replied" pill that would
open Chat is gone from the kiosk.

**A Pi draws its own screen light.** A small machine's own screen starts with the glass blur
off, and the Office's decor and rest slow down. Measured in software rendering at 1080p: two
windows at rest went from a whole core to 0.8%, and the kiosk from 18% to 4%. A phone looking
at the Pi keeps the full look.

**The install form is tidier.** The fields sit in one row, what the check found is a card with
the command folded away, Forget the saved one is a link, and the buttons come last at one
height. A wizard margin and the immersive look's label spacing were stretching it.

## 0.6.83 — 2026-10-22

**Install it again stays after an install stops.** A scan where a Pi didn't answer for a moment
marked its SSH as closed, and the row lost its Install button. Now a scan that hears nothing
keeps what an earlier one found, and a machine you've logged into before keeps the button.

**A Pi on Wi-Fi isn't told to connect to Wi-Fi.** The installer checks the internet twice, a
few seconds apart. When it still gets nothing while the machine is on Wi-Fi, it names the
network and says to try again, instead of listing networks to connect to.

## 0.6.82 — 2026-10-22

**A Pi's agent is changed in the Agents tab's own editor.** The Devices app's Controls showed
the look as a row of dropdowns. Now it's a card with **Change its look**, which opens the same
editor as the Agents tab, with swatches, chips and the figure. Choices are made here and sent
in one go with **Save there**, since each change is a login. The editor scrolls on a phone.

**Open on its screen turns on from the hub.** On a Pi whose sudo wants a password, it stopped
with "it asks for your password", because its page needs root once to use the microphone. The
password typed for the machine is now handed to sudo there for that one command, over SSH and
never on the command line.

## 0.6.81 — 2026-10-22

**A Pi hears through its hub.** A Pi set up from a hub had no voice keys and no whisper.cpp of its
own, so its kiosk couldn't hear at all. Now what it records goes to the hub over the link that set
it up, and the hub turns it into words with its own whisper.cpp or voice key. The hub's Devices
tab says when it can't understand speech yet, with a door to set it up. Each machine it sets up
may use it, as a permission you can revoke.

## 0.6.80 — 2026-10-22

**The kiosk fits a Pi's small screen.** On a 3.5-inch 480×320 screen the Office wasn't drawn
at all (a rule meant for phones hid it) and the band's sentence spilled out of its card. Now the
Office shows with its rooms side by side, the band is compact on a short screen with lines that end
inside it, a long answer gets the room it needs and keeps its newest words in view, and "can't
hear" is one short sentence. Checked at 480×320, 800×480, 1024×600 and portrait 480×800.

## 0.6.79 — 2026-10-22

**Devices: switch a Pi's things on and off, update it, or remove Bento, from the hub.** A new
Devices app in the dock lists every machine on your network (the same list as Settings →
Network). A machine with Bento has Controls: Bento running, open on its screen, listening, and big
code to the hub, each read from the machine first and read again after you switch it, so what
you see is what's true there. Update Bento there runs the update on it. Remove Bento takes the
program off and keeps its memory and settings, so installing it again picks up where it was. What
was read is kept in the list. `bento network controls|switch|update|remove` do the same from a
terminal.

**A map of your devices, with their agents.** The Devices app opens on a map: your agent in the
middle, each machine with Bento around it showing its own agent, and lines for how each is tied
to this computer. Tap an agent to open its controls.

**Change the look of a device's agent from here.** Pick its hair, skin, outfit and the rest, or
describe it in words. It changes on the device and on the map.

**Device passwords are remembered, encrypted.** Tick Remember it and a password that worked is
kept in this computer's vault. It's used when you leave the box blank, changes only when you
replace it, and is never shown again.

**Off means off on the screen too.** Found on the owner's Pi: with Bento running and Open on its
screen both switched off, the Office stayed frozen on the screen, because the window already open
was left open. Both switches now close it, on any Bento version there; switching Bento back on
reopens it when the screen is set to. The state says when its screen still shows Bento.

**Switching the screen takes effect at once.** `bento screen on` opens Bento on the desktop that
is logged in now, and `off` closes it, instead of waiting for the next start.

## 0.6.78 — 2026-10-22

**A Pi runs small code and hands big code to its hub.** On a machine set up from a hub, an
agent's Python runs on the Pi first. If it runs past a minute or needs more than 512 MB, it goes
to the hub with the one folder it works in, and the answer and its files come back into that
folder. An agent can send heavy work straight there too. On the hub it runs in a sandbox of its
own: no network, nothing of the hub visible, its own memory and time limits, lower priority, one
at a time. Setting a machine up allows it, as a grant you can revoke in Permissions.

**The hub says when its firewall is in the way.** ufw on the hub let a Pi reach only SSH and
Bento's page, so it could never join or hand anything over. Settings → Network now says the
firewall is on, names the two ports, and opens them on a yes. `bento network firewall` does the
same in a terminal.

## 0.6.77 — 2026-10-22

**A Pi installed from the hub asks nothing on its own screen.** It showed the setup questions
(*One agent, or a company?*) on a screen nobody may be standing at. Everything is chosen on the
hub, so the Pi's screen now says *Getting set up from <your hub>*, when it last heard from it,
and nothing else. `bento setup` on the Pi says the same. *Set it up here instead* is still there,
small, for a Pi whose hub never comes.

## 0.6.76 — 2026-10-22

**A Pi installed from the hub opens Bento on its screen.** The screen step tried to let the page
use the microphone first, which needs root, and on a Pi whose `sudo` asks for a password it
stopped there, before it wrote the entry that opens Bento at login. It now opens Bento first and
says the microphone will be asked for once. Chromium on the Pi's desktop also needed telling to
use Wayland, or it exited at once.

**The Pi's screen shows its install again.** The installer chose the screen page and then wiped
the choice a few lines later, so no Pi showed it. Fixed, and at the end the page hands over to
Bento full screen.

**A Pi waiting to be set up is set up even through a firewall.** A hub with ufw on dropped the
Pi's broadcast, so the Pi sat on *Waiting to be set up*. The hub now asks a machine it just
installed directly, and **Look at the network** asks every machine that answered.

## 0.6.75 — 2026-10-22

**Installing Bento on a Pi shows how far it got.** The form used to turn into a scrolling log.
It's now a card: a spinner, the step it's on out of seven, the steps done, and how long it has
taken, with the raw lines one tap away. When it's done the card says so and the row shows
Bento; when it stops, it says why.

**A failed install says why.** It said *clone failed, check the network* and nothing else, while
git had said what went wrong on the line before. The card, the toast and `bento network install`
now carry git's or apt's own reason.

**The Pi's own screen shows the install.** With *Open on its screen* on, a Pi with the desktop
shows a full-screen page with each step, which becomes Bento's Office when Bento answers. A Pi
without the desktop gets the steps on its console.

**A new install downloads 14 MB, not 205 MB.** Every install fetched the whole history and the
docs' screenshots, and on a Pi's Wi-Fi the download stalled at 86 MB. A fresh install now fetches
only what runs. On the same Pi it took 37 seconds.

## 0.6.74 — 2026-10-22

**A reformatted Pi can be reached again.** Bento remembers each machine's SSH key and refuses one
whose key changed, so a Pi you reformatted was refused on every *Check it*, with advice to edit a
file you couldn't get to. *Check it* now shows the old key and the one the machine shows now, with
**It was reformatted: forget the old key**. After you confirm, Bento forgets the old key and checks
again. `bento network rekey MACHINE` does the same from a terminal, and a refused check there
names it.

## 0.6.73 — 2026-10-22

**A machine you hid can be shown again.** *Not this one* in Settings → Network (now **Hide**,
behind ⋯) took a machine off the list for good, and nothing listed what it had hidden, so a Pi
rejected by mistake could never be set up from here again. Hidden machines are now under
**Hidden** below the list, each with **Show again**, and come back as they were, name and security
included. A Bento machine hidden from New machines goes back to waiting. The count at the top no
longer includes hidden machines. `bento network hide|show` do the same, and `bento network` names
the hidden ones.

**The Network tab is simpler.** Each machine is one line with one status pill and one button
(*Install Bento*, *Secure it* or *Set it up*), and the rest is behind ⋯. New machines appears
only when one is waiting, and Make a Zero, the SD card, keys and the standard setup are folded
under *Add a machine*.

## 0.6.72 — 2026-10-21

**Installing Bento on a Pi says why a login was refused.** It used to say the user name or password
was refused whatever happened. Now it tells a Pi flashed with Imager's *public-key only* (a password
can't log in; add this machine's key) from a wrong user or password (new Raspberry Pi OS has no `pi`
user) and from a blank password the Pi has no key for. The reason stays in the form under *Check it*
instead of only a toast, and the user box no longer suggests `pi`.

**A Pi opens Bento on its own screen when it starts.** Install Bento from your hub with *Open on its
screen* (on by default) and a screen plugged into that Pi shows the Office, full screen, listening.
On Raspberry Pi OS Lite it installs cage and Chromium to draw it, with no shell logged in on the
screen; on a Pi with a desktop it opens when the desktop logs in. The microphone is allowed for
Bento's own page only. `bento screen on|off|status` and *Settings → Appearance → Open at start* do the
same on the machine itself.

**Name its agent when you install it.** *Its agent's name* in the Install form (and `--agent-name`)
is what you call it on its screen: "Chef", "Fridge".

**Secure it no longer locks you out of your own Pi.** Turning password logins off checked that this
machine's key still got in, and nobody else's, so your own password login stopped working with no
warning. Now Secure it takes your own public key and lets it in first, and says so when you don't
give one. If you're already locked out, *Add my key* and *Turn password logins back on* (or
`bento network letin`) get you back in, through Bento's key. Installing Bento with the password
that stopped working now logs in with Bento's key instead of being refused.

**`bento network look` and `bento network install`.** The terminal can now look at the network and
install Bento on a machine from its list, by address, name or MAC, on the SSH port the scan found.

**The terminal's ledger rows are written.** `bento network`, `bento pool` and `bento face` opened the
database in a way that failed quietly, so none of their steps reached the ledger.

## 0.6.71 — 2026-10-21

**A Pi with SSH off is found.** *Look at the network* listed a machine only when SSH or Bento's port
was open, and Raspberry Pi Imager leaves SSH off, so a Pi on your network could be invisible. Now a
machine that refuses the knock is listed, and so is one whose firewall drops everything, because it
still answers when this machine asks the network who is at its address. Its row says SSH is off and
how to turn it on. The scan also asks each machine its own name over mDNS. Checked against three
stand-in Pis: the old scan found one, this one finds all three.

**A hub on Claude Code hears new Pis.** The ear that listens for a Pi saying its name started only on
a machine that could lead a community, which needs a provider model, so a hub on Claude Code heard
nothing. It now listens whatever its brain, and a hub that handed out a Zero line listens for its Zeros.

**A Zero is made by its owner.** *Make a Zero* makes a line for the person signed in, and nobody else:
there's no list of other people, and the hub refuses a line made for someone else. Anyone signed in
can make their own Zero.

**A Zero's Office is one person, drawn flat.** No lounge, no pet, no 3D.

## 0.6.70 — 2026-10-21

**A Zero belongs to a person on the hub, and works with their integrations.** On a hub with
accounts, *Make a Zero* now asks who it is for, and the line it prints carries that account's key.
The hub answers that Zero as that person: their agent, their memory, and the MCP servers, channels
and mail they set up. Integrations were already kept per account; before this, every Zero was
answered as the machine, so it had nobody's. `bento pool zero --for bob` does the same from a
terminal, and the list of machines says whose each one is.

**A Zero is light.** It starts no integrations of its own (no MCP servers, Telegram or WhatsApp),
shows one agent, and its desktop is Chat, Office (with Visit), Files, Settings and Docs. Settings
says the brain, memory and integrations live on the hub, and the Office's brain says *on* the hub.

**Settings → Network: every machine on your network, and keeping them secure.** One list of
the machines Bento knows on your network, Bento or not: what each is, whose, whether Bento runs
there and how secure it was last measured. From a row you can install Bento, **Secure it** (this
machine's key on it, password logins off, a firewall, security updates by themselves, each
shown with the exact command before it runs) and **Disconnect** (its link, its place in your
community, this machine's key on it). Passwords go off only after the key has worked on its own,
and the firewall undoes itself unless Bento can still log in. Setting machines up moved into the
same tab. From a terminal: `bento network`.

Checked against a real SSH server with sudo and nftables: password logins were refused
afterwards, a port nobody allowed stopped answering while SSH still did, and the firewall was
still on 95 seconds later. The run found that SSH refuses logins for a moment after it reloads;
Bento now waits for it.

**An update that stalled on an older copy now lands.** On a Pi where something had rewritten
`uv.lock`, `git pull` refused to run, so the install kept the old lock and tried to compile
cryptography again. The installer now resets the two generated files before it pulls, and if a
compile still happens on a copy that's older than the fix, it says so with the commands to update.

Checked with a live hub and Zero: Ada made the line for Bob, the Zero was set up as Bob's, Bob's
writer was offered Bob's MCP tool and Ada's wasn't, the answer and its file came back, and the
conversation and memory landed in Bob's home only.

## 0.6.69 — 2026-10-21

**Bento installs on a 32-bit Raspberry Pi running Buster.** The install stopped at `cryptography`
with "it needs glibc 2.31 or newer; this system has glibc 2.28". From 46.0.4 on, cryptography's
32-bit ARM wheel needs glibc 2.31, so on Buster uv found no wheel and tried to compile it with Rust.
On 32-bit ARM Bento now locks cryptography 46.0.3, the newest release with a wheel for glibc 2.28.
Every other machine keeps the current release. If a compile still happens there, the installer now
says to update uv rather than telling you to reflash, and only an OS older than Buster is told to
move.

Checked in an emulated armv7 Debian Buster container (glibc 2.28): with the old lock, `uv sync
--no-build` refused cryptography 49.0.0 for having no wheel; with the new one it installs 46.0.3 from
its wheel. The whole install then finished, with only `cffi`, `pyyaml` and `dbus-fast` compiled by
gcc. Bento ran, a vault secret round-tripped through AES-GCM, and the linked-teams certificate was
made.

## 0.6.68 — 2026-10-20

**Files go with a hand-over to another team, and what they make comes back.** When your agent hands
a task to an agent on a linked machine, it can send the files the work needs, and the files made for
it come back to your workspace, in `from-<team>/`. Ask for a deck built from `data.csv`, and the deck
lands back with you. Sending your files is asked like any other step, naming every file, and you can
allow it once, for a chat, an hour or always for that team. Only files made for the task come back:
an older file the answer mentions stays where it is, and the answer says so. The other side decides
whether files go back, with one switch on the link's card, or `bento link files`.

**Your agent's hand-overs to another team no longer stop after six.** They were all counted under
your agent's name, so after six hand-overs to linked teams, in any chats, every later one was refused
until Bento restarted. Each turn now has its own budget.

**A file sent with a task can be worked on there.** Files another team sends land in `from-<team>/`,
and the agent working the task is told where. The agents may make what goes back in one folder per
team, `for-<team>/`, without waiting for a person.

## 0.6.67 — 2026-10-20

**A Zero's memory, knowledge graph and soul live on the hub.** A Pi set up to run its work on your
main machine keeps nothing of its own mind: everything it remembers, the facts it learns and its soul
are kept on the main machine, in a section of their own called *Zero · <name>*. The Pi can be lost or
reflashed and its agent still knows what it knew. A Zero sees only its own section, never your main
machine's memory or another Zero's, and when your main machine's team works a task for it, they work
inside that section. What a Pi knew before moves there once. On the main machine, each Zero's soul is
under Profile → Soul (*Whose soul*), and its memories carry a label in Profile → Memory. From a
terminal, `bento pool mind`.

## 0.6.66 — 2026-10-20

**Make a Zero with one line.** On your main machine, *Settings → Team & Communications → New
machines → Make a Zero* (or `bento pool zero`) gives you a curl line to paste on a Raspberry Pi. It
installs Bento in Light mode with no questions, joins your Tailscale network when you add a key, and
tells your main machine it's there, over Tailscale or your own network. Your main machine sets it up
the moment it hears it, with nobody pressing anything, and says which way it heard it. The Tailscale
key is only in the line, never stored.

**One standard setup for every machine.** *Standard setup* and *Its agents* (or `bento pool
standard`) decide what every machine set up from here gets: Light mode, kiosk, its agent's name,
where its work runs, and copies of your agents with their executors. Only the tools a company
department may have travel with them.

**Its work can run on your main machine, and the files come back.** With *work runs on this hub*,
what you ask the Pi is handed to your main machine's lead, who gives it to its team. Files the answer
names come back to the Pi, into `from-<hub>/` in its workspace, up to 8 files and 2.5 MB. Your main
machine may hand that Pi's tasks to its own specialists and write into one folder for it without
asking you; anything else still waits for a person.

**A task from another team stays marked when it's handed on.** When your lead handed a linked team's
task to one of your own specialists, the specialist didn't know the task came from outside, so it
could change things without the usual check. It now carries that mark.

## 0.6.65 — 2026-10-20

**A free talk happens in the Office.** When you let your team talk, the people in it now meet at the
meeting-room table and say each line there in a balloon, one at a time, and go back to their desks when
it ends. Before, the Office sat still while they talked and showed "done ✓" over a desk after every line.
On a phone, a balloon by the edge of the screen stays on it, and names crowded round one table stay in the
room.

**A slow first start of the shared browser is waited for.** On a cold machine (a Pi's first boot, a
fresh test runner) Chromium can take more than 20 seconds to answer, and the browser window failed with
"the browser did not start ()". It now waits up to a minute, and says so when that runs out.

## 0.6.64 — 2026-10-20

**A market's day reads right on the Stage.** When numbers both rise and fall, rises are green and falls
are red, on the chart and on the map, and every value shows its + or -. A place on the map is as big as its
move, so the biggest fall is no longer the smallest pin. Every bar gets its value. Chart labels never break
a word in two: names that can't fit lie at an angle instead. On Telegram, a map's notes are all in the
picture as a grid, where only two showed before.

**Play works on a phone again.** In a short window the scene's source line slid over the controls and took
the taps meant for Play, so the story never started.

## 0.6.63 — 2026-10-19

- **Asking another machine says where the question is.** The other machine reports as it goes
  ("waiting for the person on this machine to allow deck-builder", "allowed by the person
  here", "deck-builder is working on it", each tool the lead uses) and beats every 15 seconds.
  Your Chat's live row, the Office (a thought over whoever is waiting), the TUI and the run's
  events show it. The wait is now for silence, not for the whole job: a twenty-minute deck is
  never cut off, and a machine that goes quiet for two minutes is noticed. Reported as "the
  permission was given on the other machine and the first machine is still waiting". An older
  machine that sends no progress still gets the old fifteen-minute wait.
## 0.6.62 — 2026-10-19

- **The policy map is a map.** Who has rules is on the left (your agent, specialists,
  missions, apps, linked teams), what they reach is on the right (tools, files, the web,
  agents, memory, connections…), and a line joins each pair: green when it only allows, red
  when it only refuses, amber for both. Tap a name or a place and its rules are listed beside
  the map in plain words ("may run git status…", "may not write files in /etc"), with where
  each came from and the switches to flip or remove it. Everyone with no rules is one line,
  a full-access app and apps waiting for review are a note at the top, and the places stay
  in view while the names scroll. "Trace a request" opens Flow with that agent picked.
- **The rest of Permissions, redone.** The tabs are one compact row (Flow, Map, Rules, Apps,
  Quarantine, Ledger, Patterns) with counts as badges, and "＋ Add a rule" is a button.
  **Rules** (was All grants) lists every rule as a sentence, grouped by agent or app, with
  filters for allows or refuses and for where a rule came from (you, missions, team matrix,
  app manifests, remembered); a long run of team-matrix cells folds into one line. **Apps**
  (was Review) puts the apps waiting for you first, then approved, then those with no
  manifest, folded. Every rule says when it was approved.
- **The Ledger's counts and list agree.** The list showed only the open space while the
  counts covered every space, so "2 denied" sat above "Nothing in this period". It now shows
  every space by default, with a This space switch, a space tag on each row, and the time
  first on every row. "Denied" and "asked" list decisions only, not rule changes.

## 0.6.61 — 2026-10-19

- **Permissions opens on Flow: how a request is decided.** The gate's ten steps in the order it
  reads them, each with how many of the last day's decisions it made. Try a request (who, which
  tool, the command or file, the way in) and the steps it passed turn green and the one that
  decided takes its colour, with the reason and a way to change it. Nothing runs and nothing is
  recorded. Every Ledger row now says "decided at …" and opens its own path.
- `bento grants why <who> <tool> [detail]` traces the same from a terminal, and `bento audit`
  names the step on each row.

## 0.6.60 — 2026-10-19

No release notes were written for this one; the commits since 0.6.59 are what changed (`bento update` lists them).

## 0.6.59 — 2026-10-18

**Setup starts with one question: one agent, or a company?** It also asks what it's mostly for and
whether the machine has a small screen of its own. One agent is eight steps. A company gets **Set up
your company** instead of building a specialist and a flow by hand: say what it does in a sentence, look
over the departments and people drafted for you, and make them. The other steps are one tap away at the
bottom of the rail, and in Settings as before. `bento setup` asks the same thing.

**The Stage can play a film.** For something that moves, grows or gets built, your agent can show a
short 3D animation: a few shots of a city, a rocket, a factory, rising bars, a crowd or a globe, with the
camera moving and a line said over each. The agent decides how big an answer deserves, and numbers in a
film need a source like a chart. On a phone, or without 3D graphics, it's a storyboard.
**Stuck at a sign-in code, your agent texts you.** When the agent's browser reaches a page that wants a
code while you're talking to it on Telegram or WhatsApp, it sends you a picture of the page and asks. Reply
with the code and it types it into the page and carries on, in the same signed-in session. The code is never
saved in the chat or written to the log. A password page still asks you to sign in on a screen and tap Done,
because chat history would keep a password. Before, a phone turn with no screen open stopped there with
"nobody here".

**The Stage fits a phone.** On a 390px screen the Stage's top and its controls each take one row now, with short
labels, so the answer gets the room: the map is drawn in the frame's own shape instead of a thin strip, and two
numbers sit side by side where the third one used to fall out of view. A map's numbered places are one row of
cards you swipe through, under a map that keeps at least half the room: on a phone the list had pushed the map
out entirely, and in a desktop window it was a thin strip. The narrator's line no longer covers a
card's text; it sits over a map, a picture or a video only. Full screen is offered only where the browser has
it, so an iPhone no longer shows a button that does nothing.

## 0.6.58 — 2026-10-18

**A company set up from Telegram opens on Telegram.** When the agent you're talking to on your phone
starts or opens a company, your Telegram chat moves to it. Before, only the desktop moved and the phone
stayed in the old company. `bento company` also no longer writes a company behind a running server (it
showed up only after a restart); on a machine with accounts it now says to use the Office or /companies.

**The install docs match the repo.** The clone folder is `bento-ai-os`, every command is `bento` (or
`uv run bento` from a checkout), and the README says near the top that Bento needs a model before it
can do anything.

## 0.6.57 — 2026-10-18

**A linked team's request asks you, instead of being refused.** When agents on a linked machine want your lead
or one of your agents and you haven't decided that yet, your screen shows who it is and what they want, with
Allow, Deny and Allow & remember (which writes the link's rule). Only for a linked team; a block you set still
refuses, and every card is in the ledger.

**Open your companies from Telegram.** `/companies` lists them with a button to open each, and `/company <name>`
opens one; `/company` shows the open one's departments. Your desktop follows.

## 0.6.56 — 2026-10-18

**The Stage on Telegram says something.** A map now numbers its places and lists what happened at each one
under it, where before those notes showed only on hover and a phone never saw them. Lines join places only when
they're a journey. Telegram sends the story before the words, with your question on top, and tells it aloud as an
audio message when this machine has a speech engine. Your agent is asked for a story with a point: what matters
most first, then the detail, ending on what it means for you, with every caption a takeaway.

## 0.6.55 — 2026-10-18

**Two people on one Telegram bot are answered side by side, and the Office moves with a phone turn.** A message
is saved and shown the moment it arrives. A long thread's history used to be rebuilt first, with a model call to
shorten it, so it waited minutes while a newer, shorter chat was answered; on Claude Code that rebuild wasn't even
used. And a turn from Telegram or WhatsApp now reaches your screens like a desktop chat: the lead's desk lights up,
each step shows in the Office, and Chat streams it when that thread is open.
## 0.6.54 — 2026-10-18

**The Brief comes to you on a schedule, and plays as a story.** At the times you choose (8:00 by default) it
gathers what's waiting and what's new, and delivers it: a card on your screen with ▶ Play, the digest and the
story on Telegram, and a line in Missions → History. ▶ Play turns your Brief into a narrated Stage story built from
its items: how much is waiting, what needs you, the decisions, where it comes from. An AI summary on top is one
tick away. Set the times on the Brief page or with `bento brief schedule 08:00,18:00`.

**The Brief page reads at a glance.** A greeting, the counts as tiles, and long notes folded to a line. The same
item filed by several runs is one card, and Done answers all of them.

**Stage tables keep their last row.** The caption no longer covers a table's, a list's or a number grid's
bottom row, and number columns line up under their headings.

## 0.6.53 — 2026-10-18

**Bento starts again on Python 3.10.** The Telegram story page put a backslash inside an f-string expression, which
Python 3.10 refuses, so `agentos.stage` would not import there. 3.12 and later were fine.

## 0.6.52 — 2026-10-18

**Your lead hands work to a linked team, and you can watch it go.** Aria can now give a whole task to the other
team's lead (`lead@team`), who works it with their own specialists and departments, or one part to one of their
agents (`name@team`). She's told which teams are linked and can list who on each she may ask. The first
hand-over is asked, and *Allow & remember* makes it a rule in Permissions. The hand-over and the answer show in
Chat, the Office (a paper out by the door and back) and the Telegram comic strip.

**A machine with no agents can offload to another.** A link can now let the other team hand whole tasks to your
lead: tick it on the link in Settings, or `bento link allow <team> lead`. Your lead works their task with your team
only: it can't read your files or run your shell for them, and anything that needs a person comes to you.

## 0.6.51 — 2026-10-18

No release notes were written for this one; the commits since 0.6.50 are what changed (`bento update` lists them).

## 0.6.50 — 2026-10-18

**The Stage on Telegram is pictures in the chat.** It was an .html file to download and open somewhere else, and
on some phones it drew nothing. Each scene is now drawn on this machine and sent as an album, with its title,
caption and source under each picture; a video comes as a YouTube link Telegram plays in place. WhatsApp gets the
same pictures. Without a Chromium on the machine, the page is sent as before.

**Telegram replies are formatted.** Bold, bullets, headings, code and links show as Telegram shows them, instead of
stars and dashes.

**Charts and numbers read better everywhere.** A long category name wraps to a second line instead of ending in
"…", and a unit sits where people write it: "10–15 years", "$2.6 billion".

No release notes were written for this one; the commits since 0.6.49 are what changed (`bento update` lists them).

## 0.6.49 — 2026-10-17

- **The Applications launcher's "In a window" tick sits beside its words again.** The checkbox was stretched to
  90px by the toolbar's input rule and stood apart from its label.
## 0.6.49 — 2026-10-18

**Every account's Telegram works after a restart, with nobody signed in.** Each account's bot used to start
only when that person first used Bento after a boot, so a phone got no answer until somebody signed in. Now
every account with Telegram switched on starts polling with the server. Two accounts sharing one bot token
start it once, and the second account's log says why.

**Add people from your phone.** The owner's Telegram console has `/people`, `/allow @name` (or a chat id) and
`/block`. Somebody allowed before they've written is let in on their first message.

## 0.6.48 — 2026-10-17

**The test suite no longer uses the model running on your machine.** An in-process test server picked a
default model at start from whatever answered locally; on a machine running Ollama, tests that expected no
AI got one, slowly and not every time. That was `test_company_objective::test_the_routes` failing on every run
there and the route tests that flickered. `AGENTOS_NO_AUTOPICK` (set for every test) keeps the pick off; a
running Bento still picks a model as before. The suite also runs in about two minutes instead of six.

## 0.6.48 — 2026-10-17

**Several tasks at once: each running one gets a desktop, and Telegram runs them side by side.** Asked for
as "use desktops for different chats, scroll between them … as tasks complete the desktop can close, asking
the user; in Telegram mode the backend should handle it".
- When you leave a chat while it is still working (to start another task), it moves to a desktop of its own
  in a Task window that keeps showing its progress and takes more messages. The desktop switcher names it and
  shows a dot while it works; scroll over the switcher to move between desktops. When it finishes you are
  asked whether to close its desktop.
- On Telegram, each chat works on its own: somebody else's message no longer waits for yours. A message you
  send while it works is taken into what it is doing on Claude Code, or runs right after, in order; it no
  longer says "still working".
## 0.6.46 — 2026-10-17

**Telegram tells you when it goes offline and when it is back.** Asked for as "when the agent is coming up
or going down, that message needs to be sent". "▼ Aria is going offline to install an update" as it stops,
"▲ Aria is back online, updated 0.6.43 → 0.6.46" as it starts, and after a crash or a power cut, when it was
last seen. `/updown off` on Telegram turns it off.
## 0.6.45 — 2026-10-17

**Telegram gets the Stage, you decide who else may talk to it, and phone chats are easy to find.** Reported
as "on Telegram I am not getting the stage, I am not getting an option to authorize other people, and the
telegram chats are not visible in the Chats".
- A turn from Telegram or WhatsApp is told that its scenes are sent to the phone as one page after the reply,
  so it shows them; before, it answered in words. WhatsApp now gets that page too.
- When somebody new writes to your bot, you get their message with **Allow** and **Block** on Telegram and
  an **Allow** on the desktop; they hear back when you let them in. Settings → Channels → Telegram has a
  **People** button for everyone who wrote.
- Chats has an **On your phone** section, first, for your Telegram and WhatsApp threads.
## 0.6.44 — 2026-10-17

**Every execution as one JSON file.** Asked for as "for every execution I should be able to get the json file
to see what happened, what the office was and what executed, so I can send it to the AI to analyse and fix the
problem". **⤓ JSON** in Chat, on each run in Missions → History, and `bento trace` in a terminal give one file
with the messages and each step, every run it started (a department's desk, its people, each review, the
audit) with its events, every decision the permission gate made, the log lines, the scenes shown, and the
setting: the brain, autonomy, the company, its departments and who had which tools. Secrets are masked.

## 0.6.43 — 2026-10-17

No release notes were written for this one; the commits since 0.6.42 are what changed (`bento update` lists them).

## 0.6.42 — 2026-10-17

**What you type while Claude Code works reaches it at its next step.** Reported as "when I queue a message,
it should be taken into the run to see if it belongs to what it is doing". A chat turn on Claude Code now
keeps its input open: a message sent while it works goes to it straight away, it is folded into the same
answer, and the chat shows "took in: …". After the answer, a new message starts its own turn as before. A
message with pictures still waits for its own turn.
**When nobody can do a step, the team finds a way, and you say yes.** Reported with a Research memo that
stopped at "no specialist had a shell or Python, so no backtest was run", then "Aria has a lot of other
agents but isn't using them", "if it finds no one, it should build that", all within the permission check.
- Any specialist, or Aria, can ask you for an ability it lacks (today: running Python). You answer on a card,
  every time; a yes switches the department's "Can run code" on, and each run still asks.
- Aria is told what each department can and cannot do, and what to do about a gap: ask you, hand the step to
  someone who can, build a specialist for it, or do it herself, then finish the job.
- Aria on Claude Code can build specialists. One built for a single job is offered to you with Keep / Remove,
  and goes after a day if you don't keep it. Any new agent still asks you the first time it is given work.

**Aria knows who she is on Claude Code, in schedules too.** A forwarded turn never heard her name, her soul
or, in a schedule, the company it works for. It does now.

## 0.6.41 — 2026-10-17

**The Stage plays like a film.** Reported as "the look and feel is really horrible, it needs a very good
immersive experience", with pictures, videos, sound, going deeper and versions.
- The Now tab is a dark theater: a slow field of light behind each scene, one progress segment per scene, a
  big title, and the narrator's line arriving word by word as a subtitle. Maps glow, with arcs between places;
  charts have light under the line; numbers are large and lit.
- **Pictures and YouTube videos** are scenes too. Asked how to do something, the agent now searches for a
  good tutorial video and a photo, and shows them with the steps.
- **♪ Music**: a soft score made on your screen, no files. Off until you turn it on; it stops with the window.
- **⤵ Go deeper** on any scene asks for it as its own story, which plays next with a way back.
- **Versions**: asking in the chat to change what is on the Stage shows the whole story again, and the
  version before is one tap away.
- The Telegram page uses the same look, and carries pictures you made.

**The Office scene is the comic again.** It had become a 3D slab across the wallpaper; Office HQ is the 3D
one. The comic now lays its rooms out to fit the band, so everybody is visible.

## 0.6.40 — 2026-10-17

**An update reaches the Bento you are looking at, and the page asks you to refresh.** Reported as "my Bento
has been updated but the UI doesn't have it" and "when I update Bento this should be done directly; if the UI
doesn't have it, ask on the UI to refresh".
- `bento` in a terminal updated the copy it runs from, then restarted a service that starts from a
  different copy (a development tree). It now asks the running Bento where its code is and updates that
  copy too, then restarts once, and only if something changed.
- After Bento restarts into new code, an open page says so and offers Refresh.

**Office HQ is drawn at the size it is shown.** Switching from the Office scene to Office HQ kept the
Office's smaller layout, so the rooms came out three times too big with the cards in a corner. The office
now lays itself out again whenever its area changes.

## 0.6.39 — 2026-10-17

**Answers are shown, not only written: the Stage.** Asked for as "if I ask what are the hottest places on
earth, it shows them on a map in front of me … every answer becomes a story".
- While your agent answers, it can put scenes on the new Stage app: a chart, a world map with places and
  countries, key numbers, a timeline, a chain of steps or a table. They arrive as it works, so with Claude
  Code the map is up long before the written answer. Each scene is read aloud when voice replies are on.
- **Answer BIG** (on by default, in the Stage and Settings → Appearance) has the agent show answers that
  have numbers, places or a story without being asked. Off, it shows things when you ask.
- Every story is kept with its chat: a ▶ Play chip sits under the answer, and the Stage's Library lists
  everything you were shown.
- ★ Keep makes a story a board, and a board can ask its question again every hour, day or week, so it
  stays current. Refreshes show up in Missions → History.
- Numbers carry their source, or say "Illustrative, not data".
- You can hand the Stage to one of your own apps: it gets each scene as an `appstage` event.
- On Telegram, an answer with a story is followed by one page that plays the whole story on your phone.
- In a terminal, `bento stage` shows the stories as text, and `bento stage big on|off` sets Answer BIG.

**Office HQ's room cards stay on their rooms.** Reported with a screenshot of the cards bunched in one corner
and the rooms elsewhere. The 3D office sits in the wallpaper layer, which is drawn larger than the screen and
moves with the mouse, while the cards sit on the desktop above it. Where the picture is now measured every
frame, so the cards and taps follow it.

## 0.6.38 — 2026-10-17

**An update no longer freezes Bento while it checks itself.** Reported as "my Bento has been updated and
restarted, but when it loads it shows the old 0.3.0".
- Installing an update runs the test suite to check it, which takes minutes. That ran inside the server
  and stopped it answering anything, so the page sat on "Updating…". It now runs alongside, and the desktop
  keeps working.
- `bento` in a terminal only talks to a running Bento that serves its own home. The suite's terminal tests
  were reaching the live server, which during an update was the frozen one, and could fail because of it.

## 0.6.37 — 2026-10-17

**A department's approvals show up in the chat you asked from.** Reported as "when the approval is given and
it moves to the next thing it doesn't pop up", from the Office with Claude Code.
- Each step a department asks about (handing work to someone, running code) is now drawn in the
  conversation it belongs to, in Chat or in the Office's chat, and floats on top when that place is out of
  sight. It used to be sent with no conversation, so it landed wherever Chat happened to be.
- Opening the Office while a task runs shows what it's doing so far, not just your question.
- The Office's message box hint fits on one line.

## 0.6.36 — 2026-10-16

No release notes were written for this one; the commits since 0.6.35 are what changed (`bento update` lists them).

## 0.6.35 — 2026-10-16

**The Office's chat is your chat, and work actually reaches the department.** Reported as "if I am typing on
the Office it is not appearing in the chat" and "when I gave the work to Aria it is not giving to any other
agent". Both were measured on a copy of the reporting machine, with its real Claude Code, before and after.
- Typing in the Office continues the conversation open in Chat, or starts a normal chat that Chat opens
  on. A message sent in either place shows in the other while it runs. It used to go into a hidden
  "✦ Office" thread, filed under Copilots, where Aria was told she was a helper inside the Office app.
- Aria now reads who does the work first: the company and its departments, then specialists outside
  them, then the rest. Before, the first thing she read said she could not use Bento's tools, the
  department rule was last, and the team list named the other company's people. With the same NIFTY
  question she now hands it to Research.
- A department's work is no longer cut off after a minute. Claude Code waited about 60 seconds for any
  one hand-over, so Research's specialists "timed out" while still working. It now waits up to 45
  minutes; in the test, the head of Research ran 8 minutes and came back.
- When work reaches you for the final sign-off, you're told you have no tools in that step. The answer
  had been a tool call written out as text, which counted as no sign-off.
- A department can be allowed to run code. In the Company panel, tick **Can run code** (or `bento company
  code Research on`), and its people can run Python, for example to backtest a strategy. You're asked each
  time, even at full autonomy, and the card lets you remember it. New Tech departments start with it.
- Running Python works inside the sandbox. It used Bento's own Python, which lives in a folder the
  sandbox hides, so every run failed with "No such file or directory". It now uses an interpreter the
  sandbox can see.
- The auditor's verdict counts when it comes after a short preamble ("Verdict follows." then FAIL). It
  was being recorded as unchecked. A pass still has to come first.

## 0.6.34 — 2026-10-16

**Work goes to the person whose job it is.** Reported as "even though I made an office, they are not
delegating the tasks to the most responsible". The lead heard every specialist in one flat list beside the
departments, so it handed a whole video to the Studio's head, and the scriptwriter and animator never saw it.
- People in a department are now heard only as that department's people, with their titles and what the
  department does. The lead is told to pick a department by what it does and to send its work through the
  desk, never to one person, not even the head.
- Inside a desk or a mission, the orchestrator gives each piece to the person built for it rather than
  handing the whole job to one of them.
- A team of more than twenty specialists names the rest instead of leaving them out.

**Finding what a job needs, and asking before connecting it.** Asked for as "if I say build a video of a
certain type, it should look in the memory, find the right MCP and ask to connect, and look for skills out
in the open when something is not there".
- Your agent looks in one place first: tools that are ready, skills, the people whose job it is, tool
  servers installed but switched off, and what it remembers. When nothing here fits, it searches the open:
  skills on GitHub (Anthropic's public collection first) and MCP servers.
- Installing a skill or connecting a server asks you every time, full autonomy included. The card for a
  skill shows its whole text and anything worth a second look, and what gets installed is exactly that
  text. Only your own agent can ask; specialists, apps and missions can't.
- An agent on Claude Code now does all of this through Bento, and can use a server you just connected in
  the same turn, so every call is checked and recorded.

## 0.6.33 — 2026-10-13

**Windows that are real processes, shared with your agent.** Asked for as "turn the window manager from
a fake HTML desktop into a real session compositor": your own signed-in browser, terminals that stay, and
native apps, each one a live window you and the agent both use.
- **Web is a real Chromium**, streamed into its window and signed in where you signed in. Your agent reads,
  clicks and types in the same tabs. When a page wants a password, a code from your phone or a CAPTCHA, the
  window pulses and asks you; you do it in the window and the agent carries on in the same session. Clicks
  are asked for per site, and words read on one site never spend your session on another.
- **Terminal sessions stay.** Close the window and the shell keeps running; open the Terminal and you are
  back with what it printed. Your agent can read a session and type into it. Typing into an editor, ssh or a
  `[y/N]` prompt always asks you. `bento terminal attach` joins the same session over SSH.
- **Installed apps in a window.** Tick *In a window* in the Apps launcher: the app runs in its own invisible
  display on this machine and is drawn in a Bento window you can use from a phone. Your agent can look at
  it and click in it, and asks first. Needs Xvfb, xdotool and ffmpeg (or sway, grim and wtype).
- `bento windows` lists the browser's tabs, terminal sessions and app windows. An agent on Claude Code,
  Gemini CLI or Codex reaches all three through the same door as its team.

## 0.6.32 — 2026-10-13

**Five things worth showing somebody else.** Asked for as a list: a drama reel, an arena, a desktop
that notices your routines, a lent agent in a friend's huddle, and a time machine for what agents changed.
- **Drama reel.** Your crew's real argument, the step the gate refused, the fix and the ship, told as four
  acts. Save it as a 15 second clip (9:16 or square) with the agents' voices, record 15 seconds of the
  scene you are in, or get a 4-panel strip. Every one carries a small `bento-ai-os` footer, and nothing is
  sent anywhere. `bento drama strip reel.png` paints the strip from a terminal.
- **Arena.** The same task to two or four brains at once, side by side: local models, cloud models or
  agent CLIs. Each pane shows time, tokens a second, tokens, cost, refusals by the gate and steps, live.
  It never says which answer is better. `bento arena run "…" --vs 1 --vs 2`.
- **Watch me once.** Do the same few steps twice (open Logs on errors, then the Brief, then WhatsApp) and
  a card offers to make them one click: a routine pinned to the desktop, and if you like, played every
  day at 9. Only the doors you went through are noticed, never what you typed. Off in Settings →
  Appearance.
- **Time travel.** A checkpoint before every step that changes a file, the memory, the graph or a skill.
  The scrubber shows what going back would undo, then rewinds files, memory and the open windows.
  Nothing is deleted: what a rewind replaces is set aside. A shell step is marked as one it cannot undo.
  **Fork** asks the same question again from that step on another brain. `bento timetravel`.
- **Guest pass.** Lend one of your specialists to a friend for 1 to 60 minutes. It answers in words only,
  with no tools on your machine, so your files and keys stay out of reach. On their side it can sit in a
  huddle as `auditor@you` and stands in their World, and the link ends itself when the time is up.
  `bento link pass auditor`.

## 0.6.31 — 2026-10-13

**Give work to a department by name, and Aria hands it on.** Asked for with three screenshots: the
Office window blank, the HQ scene, and Aria searching the web herself for "which products are
viral", with the question "why are no agents being invoked?"
- **The Office window draws again.** With Office HQ as your desktop, opening the Office window
  left it dark: the desktop kept the 3D office. The window now takes it, and gives it back when
  it closes.
- **`@Sales …` gives Sales the task**, in Chat, the prompt bar, an app's agent panel, the
  terminal chat, Telegram and WhatsApp. Its head leads it, the bosses above sign it off, the
  auditor checks it, and the answer comes back in the chat under the department's name. Typing
  `@` suggests your agents and departments.
- **Aria hands real work to the department that fits**, on the built-in brain and on Claude Code,
  Gemini CLI or Codex, through a new `department_task` tool that goes through the permission gate
  as starting that department's desk.
- **Office HQ shows the conversation beside the action.** On a wide screen the prompt bar and its
  answers are a column on the right, the office fits on the left, and the camera moves to the
  department that is working. Zoom goes down to a single desk, with ＋ − ⤢ on the picture.
- **Who may ask whom, per agent or per department.** Switch it in ▦ Company or Settings → Team &
  Communications: colleagues in a department may ask each other, and a department grid decides
  between departments. A block between two agents still holds.
- **A department can have an executor**, used by everyone in it who has none of their own.
- **A new department starts with a kit.** The setup asks a question or two (where are your
  customers, where do questions arrive) and proposes the tools, skills and MCP servers teams like
  it commonly use. Skills are shown in full and made only when ticked; servers are never
  installed, and the department's card says **Set up** for each. A department you already have
  gets the same sheet from its card.
- Terminal: `bento company permissions|allow|block|ask|hands|kit`.

## 0.6.30 — 2026-10-13

**Give the company an objective, and keep more than one company.** Asked for as "there has to be
an objective defined by the user, and it would require missions, schedules and tasks … that user
may have different offices as well: a services company and a manufacturing company".
- **The objective drafts the work.** Say what the company should achieve when you set it up (or
  later, with **Plan the work**) and the draft gets missions that repeat, most on a schedule, and
  tasks to start now, each given to a department. You see all of it, untick what you don't
  want, and the button counts what will be made.
- **Missions start off, tasks wait for you.** Each mission is a mission in Missions with its
  department as the team; its schedule runs once you switch it on. Each task waits on the task
  board with **Start it**. A mission's runs go up the same sign-off chain and past the same
  auditor as the department's other work.
- **Several companies, each its own setup.** **＋ New company** opens an empty office of its own,
  with its own look, people, objective, missions and space. The **Company** list switches
  between them; the office, the cards, the board and the space chip all follow. A scheduled
  mission of a company you are not in still runs, signed off by its own bosses.
- **Production, Quality and Delivery** join the catalogue, for makers and services firms.
- Terminal: `bento company objective`, `todo`, `start`, `companies`, `new`, `open`, `drop`, and
  `setup --objective`.

## 0.6.29 — 2026-10-13

**Every boss signs the work off, up to your agent.** Asked for as "the department team reports
to the boss that does the QA, that boss may report to other bosses, and finally Aria is the main
boss. Every boss acts like a gate of quality review."
- **Reporting lines.** A department reports to another department or to your agent (the
  default): **Reports to** on its line in ▦ Company, or `bento company chain tech ops`. A loop or
  a line more than four departments deep is refused.
- **Each boss is a gate.** A finished task goes to its head, then to the head of each department
  above, then to your agent. Each one approves it, sends it back with what to fix, or passes a
  decision up. Bento walks the chain itself, so no department can skip it.
- **Sent back means fixed by the same task**, with the boss's notes, then checked again from the
  bottom. After two rounds of fixes, or a decision only you can make, it's in your Brief.
- **You can watch it in the Office.** The work is carried desk to desk, room to room, up to your
  agent's office, and each answer is said at the reviewer's desk.
- The board shows each task's chain (kai ✓ → maya ✓ → Aria ✓), **Held** lists what's waiting on
  you, every answer is a `company.review` ledger row, and the result says who signed it off.
  **Sign-off** chooses every boss up to your agent, each head only, or nobody
  (`bento company review`). The independent auditor still checks the final work.

## 0.6.28 — 2026-10-12

**The Office in 3D, and a big team that doesn't clutter it.** Asked for with a screenshot
of an isometric agent HQ: "I want my office to look like this, but when I add so many agents
it becomes really cluttered".
- **Rooms around the Brain.** Each department is a room on a ring, with your agent's office
  at the top and the Brain in the middle. Paths run from the Brain to every door. A memory
  tool sends a spark to the Brain, and its card counts your memories and facts. It is the
  new default; **✎ Design → Look**, `bento office look flat` or the agent's `set_office` gives
  you the comic floor plan back.
- **A room has four desks, and everyone else is on its card** ("Engineering · 7 agents · 3
  running", with faces). Who has a desk follows the work: the head first, then whoever is
  working or waiting for you. Somebody who gets work walks in from the door and sits down;
  somebody working never loses their desk. Only people on the move have a name tag.
- **Tap a room or its card to look inside**: the camera moves in, every desk is named, and a
  list has the whole department with what each one is doing. Scroll to zoom, drag to look
  around, Esc to go back. The ring takes the shape of the window (wide, phone, desktop scene).
- Measured in Chromium with software rendering, nine rooms and twenty agents: 2.3 to 5 ms a
  frame, 152 draw calls. A screen with no 3D graphics gets the flat office and says why.
- **Office HQ, a desktop scene.** The 3D office as your whole desktop, behind the prompt bar
  (Settings → Appearance → Scene). Its cards take taps, and a name there opens the Office.

**An office, not a classroom.** Reported as "all of them are facing me, while they can be
facing the wall".
- **People face their work.** Desks stand against the walls under windows onto a city, so you
  see people from behind with two screens over their shoulder. A screen lights and its code
  scrolls while that person works; somebody between tasks turns their chair into the room.
- **People are 3D now**, the same characters as in Chat, seen from the front, the side and
  behind. They turn the way they walk, towards whoever they visit, and to the middle of the
  meeting table, and the office chair turns with them. The painter draws the back and side
  views (`bento`'s one painter, `?body=1`).
- **Every room is furnished like one.** Your agent's desk faces the door with a laptop and two
  visitors' chairs; the meeting room has a long table with a chair at every place; departments
  have carpet under the desks, a board with sticky notes and a water cooler; the lounge has a
  coffee bar and a foosball table.
- Measured in Chromium with software rendering, nine rooms and twenty agents: 3.4 ms of CPU a
  frame (3.3 before) and 152 ms for the whole picture (140 before), about 300 draw calls.

**Apps that feel finished.** Asked for as "the apps App Studio makes don't have a serious jive
to them: more engaging, more intuitive, more reliable".
- **A new kit and a few helpers in every app.** Heroes, tabs, chips, toggles, progress, stats,
  lists, avatars and loading skeletons, in the desktop's accent. `appToast`, `appConfirm`,
  `appCelebrate`, `appIcon`, `appShare` and `appFmt` save each app writing its own, and the
  builder is told to open on something you can try at once, with one obvious thing to do.
- **Chat builds get the same bar as App Studio.** The agent CLI reads `APP_BRIEF.md` beside the
  file it writes, the app is checked when it finishes, and Claude Code gets one turn in the same
  session to fix anything broken. `create_app` answers with the same check.
- **Two new checks.** A script that doesn't parse (Node reads every inline script), and
  `confirm()` or `prompt()`, which the app's sandbox always answers with "no", so "Delete this?"
  never deleted anything.
- Measured with real Claude Code on three one-line asks, before and after: all six builds
  finished with no page errors, at $0.76 to $1.11 each. Before, one of the three deleted with
  `confirm()` and none had an example to try; after, all three open on one obvious action and
  fill themselves with **Try it with an example**.
- **The starter app on the setup screen saves now.** It called `appData.set('note', …)`, and the
  runtime takes one object, so the note was gone on reload.

## 0.6.27 — 2026-10-12

**Calm agents, the Office awake for chat and builds, and "Always" that sticks.** Four reports.
- **The World's agents no longer move about erratically.** Pacing piled its sway on top of an
  easing position and turned the figure round at every step; a tantrum shook forty times a
  second. Every pose is now slow, small and eased in, and never flips the figure. Measured in
  Chromium: pacing 2.59 → 0.40 units and 8 turns → 0; a tantrum 0.62 → 0.11; a cheer 0.54 →
  0.14. Answering an approval ends "waiting" at once (it lasted half an hour).
- **Working is a light "…" bubble over the head with a slight nudge.** Tap it to open the
  chat, App Studio or the run; the agent's card has the same button.
- **The Office shows work that started before it opened**, keeps the lead's desk lit for a
  whole App Studio build (it went dark after 12 seconds), and a chat ending no longer switches
  off a desk with a build still going. The board says "building an app".
- **"Always" on a shell command covers the next command like it.** It remembered only the
  first program, so `cd app && npm test` or `pytest 2>&1 | tail` asked every time. A chain now
  remembers its programs (`{cd*,npm*}`), and a line with a redirect remembers exactly itself.
- **Your lead works as the lead of its team** in chat: it hands parts of real work to the
  specialists, has a checker look at what matters, and says who did what. Measured with real
  Claude Code turns, it already handed work over in most cases; the new note adds the checker.

## 0.6.26 — 2026-10-12

**A big approval fits on the screen and says what it is for.** Reported as: when an approval
asks for something long, the card goes past the edge of the screen.
- The card's first line is what the step is for. When your agent said so just before the call,
  it is your agent's words in quotes; otherwise the step in plain words ("Build an app: Big
  Board"). Below that is exactly what will run, cut to its first lines with **Show all · 59
  lines**, so a long command never hides its end without saying so.
- The card never grows past the screen. It scrolls, Allow and Deny stay in view, and it sits
  above the notifications. Measured at 1440x900 with a 59-line script: the floating card was
  1,896px tall with Allow at y=1,894, and is now 364px with Allow at y=362. On a 390px phone it
  was 1,914px; it is now 417px, and 673px with Show all open.
- The "Approval needed" notification names the goal too, and goes away once the card is on
  screen. On a phone it sat over the card's own Allow button.
- The waiting line under the prompt bar and in Chat says *waiting for you:* and the goal, where
  it used to say *waiting for you to approve run_command*.
- Telegram, WhatsApp, the TUI, the terminal chat and `bento flow approvals` say the same first
  line, then the start of the command and how many lines are not shown. WhatsApp used to cut the
  whole message at 1,024 characters, which took the reason off the end.

## 0.6.25 — 2026-10-11

**Your agent shows as working for the whole of a build, wherever you look.** Reported with a
screenshot of Claude Code mid-build and Aria standing idle in the World, her card saying she had
started on a task but not that she was at work.
- The World checks who is working against what is actually running: your chats, an App Studio
  build and every open run. Before, it only remembered the moment a build started. Coming back to
  the World after the tab had been in the background, or a chat finishing during the build, sent
  your agent back to the bank while the build went on.
- The line under the prompt bar says *Aria is working on an app in App Studio* during a build,
  and changes as soon as a chat starts or ends rather than once a minute. It used to say *Aria is
  ready* all through a build.
- Your agent's card says *started on a task in App Studio* or *in chat* instead of *an app*.

**Chat, agents, permissions, apps and missions, walked end to end on a machine with accounts.**
Asked as "check end to end if the experience is stitched". One person, a stand-in brain that calls
the real tools, and a browser: a file write approved in chat, a hand-over to the researcher, an app
built from chat and opened from its chip, the app calling the OS, a schedule for the app, and a
mission drafted, enabled and run into the Brief. Five things were broken and are fixed:
- **Apps on a machine with accounts could not reach the OS at all.** Every `appTool`, `appLLM` and
  `appData` call came back "sign in required", because the app's sandboxed frame sends no cookie.
  The app's own token now gets it through, as the person who opened it, on the app's routes only.
  Locking the screen pauses it and signing out ends it. The same fix covers apps opened from a
  remote browser.
- **The first account's agent could not save into its own workspace,** even after you said yes
  ("this belongs to another account on this machine"). That workspace is now shared with that
  account, and `bento migrate` (run on every update and start) fixes machines that already have
  accounts.
- **Reopening Chat right after closing it left a chat that sent nothing.** A closing window now
  gives up its place at once.
- **The Permissions ledger counted permission changes as refusals.** A mission writing its own
  rules showed up as "Most refused" and in the denied count. Those rows are now counted as changes.
- **An app asking for the AI read "llm_generate {}"** on the approval card. It now says *use the AI*.

`packaging/dev/stitch-e2e/walk.py` runs the whole walk again and prints what it finds.

## 0.6.24 — 2026-10-11

**Your agents show when they work, and their faces show where they talk.** Reported with
three screenshots: Claude Code building an app in App Studio while the World stood idle, the
Studio labelling the builder "▲ Aria", and Chat drawing a plain dot where Aria's face goes.
- An App Studio build is your agent at work. In the World your agent goes to work when a build
  starts and feels it when the build finishes or fails. The Office, the Crew stage, the Mind and
  the dial see each build and its tools too. Before, build events went to App Studio and nowhere
  else.
- App Studio shows your agent's face beside its messages, and yours beside your own, as Chat does.
- **Faces beside messages** is remembered for each account. It was one setting per browser, so
  turning faces off while signed in as one person turned them off for everyone who signed in on
  that browser after, including the face in the menu bar and the dock.

## 0.6.23 — 2026-10-10

**A schedule for an app belongs to that app, and Chat, App Studio and Missions all show it.**
Asked with a screenshot of App Studio's Builder: *Can you update it every 10 mins* got a line
naming a build folder and a spending ceiling, a full rebuild, and no schedule anywhere.
- The Builder says *Claude Code is changing it. This build can spend up to $25.00.* instead of a
  folder path, and names the brain as *Claude Code on opus*.
- App Studio can set up a schedule for the app you are changing, on either brain. You approve it
  on the usual card, and the Builder says *Scheduled for this app* with **Open in Missions**.
- A new **Schedules** tab in App Studio, beside Versions and Permissions, lists what keeps the
  app up to date. **Missions → Schedule** shows the same rows with *for <app>* and **Open app**.
- In Chat, Claude Code, Gemini CLI and Codex can now set up a schedule too (they could only draft
  a whole mission), and the chat offers **Open in Missions** for it, as it already did for the
  built-in agent. Name the app and the schedule is that app's.
- A schedule's run can save into its app's data (`update_app_data`), so *update it every 10
  minutes* works while the app is closed. An open app hears about it and reloads. A run that
  belongs to an app can change only that app's data.
- An app's own `appTool('schedule_task')` is filed under that app, and asking for the same
  schedule twice keeps one.
- `bento job schedules [APP]` lists schedules and the app each is for. The terminal app's tasks
  tab names the app too.
- A change in App Studio builds from the app's current version. It used to reuse the file left
  by an earlier build in a folder named after the app's old name, so a change made in Chat since
  then could be built over.

**An app's AI answers on your agent's brain, and every step is the app's permission.** Asked as:
"the app may call the agent, the agent may use executors and MCP, and the rest follows the
permission system; the app has its own permissions too."
- `appLLM`, `appLLM.stream`, `appChat` and `appAgent` (and the ✦ assistant built on it) asked
  only for a provider model, so on a machine whose brain is Claude Code every one of them said
  "no model configured". They now answer on the machine's brain: Claude Code or Gemini CLI with
  none of their own tools switched on, or your provider model. On Codex, which keeps a shell of
  its own, apps answer on the provider model or say why they can't.
- `appAgent` on Claude Code or Gemini CLI thinks there and does everything through this OS: the
  tools it can see are the ones the app may use, MCP servers included, and each call goes
  through the same gate as a chat turn, as the app.
- Calling the agent is now the app's own permission (`agent.invoke agent:main`). Before, an app
  with no grant could start the agent, and only the agent's steps were asked. The consent screen
  lists it for an app that uses `appAgent` or the ✦ assistant, and an app that never got it asks
  once on the card, with Remember.
- Which brain an app reaches is a decision too (`model.use model:<brain>`), open unless you deny
  it for that app. Every one of these is in the ledger under the app, and the spend is in Usage
  under the app.
- A quarantined app is held on its AI doors too. `appLLM` used to be checked there only because it
  went through `/api/tool`.
- `appContext()` says which brain the app's AI answers on, and why not when nothing can.
- The consent screen no longer proposes `tool:appAgent*` or `tool:appChat*` from an app's
  activity: those are the runtime's names for the two permissions above.

**Found by walking the whole thing through in a browser** (a stand-in for Claude Code, the real
server and page):
- A new app built in App Studio is named by its `<title>`, as one built in Chat already was. It
  was named after the first 40 characters of the request.
- The App Studio approval card says *App Studio, for Volume Tracker* instead of *another chat*.
- The *approval needed* toast goes away once the card is answered. Its Review button stayed up
  and opened nothing.
- Missions → History names the app a scheduled run refreshed, with **Open app**, where it said
  *scheduled prompt*.
- The activity line for a schedule reads *every 10 min: …* instead of the raw arguments.

## 0.6.22 — 2026-10-10

**An app built in Chat shows its chat in App Studio.** Reported with two screenshots: Claude Code
built a stock tracker in Chat, and App Studio's Builder pane showed only its intro text.
- Every app version now records the conversation it was made in. App Studio's Builder shows that
  chat for an app built in Chat, with **Open in Chat**, and the Studio's own builds the same way.
- A follow-up in the same chat (*make the table sortable*) changes that app as its next version,
  instead of building a second one.
- The app names itself from its `<title>` (*Volume Compression Tracker*), not the first 60
  characters of the message. A new app whose name is taken gets a number instead of quietly
  becoming a new version of somebody else's app.
- The chat offers **Open in App Studio** when Claude Code, Gemini CLI or Codex builds an app, as it
  already did for the built-in agent. Version notes say what was asked (*in Chat: …*).
- A turn stopped after the app was written still installs it. One stopped halfway through writing
  the file installs nothing, and the chat says where the unfinished file is.

## 0.6.21 — 2026-10-09

**Settings, looked at tab by tab and tidied.** Every tab was photographed at desktop size and
on a 390px phone before anything changed, and each fix below came from those pictures.
- **Settings save themselves.** The Save at the foot of every tab covered only some of what
  was on it, so some settings applied at once and others waited, and a name typed and then
  left for another tab was lost. Now a field saves when you flip it, pick it or leave it, and
  the header says Saved. Cards that talk to another service (a channel, a mail account, the
  locale) keep their own Save.
- **AI providers** is a third shorter. A cloud provider you haven't switched on is one line,
  and its key and models open when you switch it on. Agents that aren't installed are one row
  each with Install and Docs, and the command Install runs is behind the ⓘ instead of printed
  in full.
- **Agents** splits who your lead agent is (name, look, brain, executor) from how it works
  (workspace, steps, long conversations, build model). Sharing is three cards: share, host
  and fork, with switches instead of bare checkboxes.
- **Team & Communications** is in groups: Models, Asking each other (with the matrix and the
  limits, now small boxes), Free talk, Linked teams, Community and Messages.
- **Channels** opens on the ones you set up (Remote, Telegram, WhatsApp). The always-on
  built-ins come after, without a row that only said "always on". A channel's setup steps
  open only once you switch it on.
- **Accounts** opens on mail and calendar, with GitHub last. App registration is folded, and
  a sign-in button that needs it says so in one line with a link.
- **Voice** has a Listening group: what understands speech and the mic language. It used to
  be under Appearance → On this screen, which now says in one line when nothing can hear.
- **Appearance** puts the immersive look and its scene with the theme. **System** starts with
  the version, and drops a link to Permissions, which is its own tab now.
- Text that ran into a card's edge lines up with its rows, a named card keeps its name at
  reading size in the immersive look, checkboxes are drawn in the accent at a size a finger
  can hit, the Accounts tile has a colour, and cut-off labels are shorter.
- Searching Settings for words inside a card ("api key") no longer hides the card.
- Fixed: a Microsoft client id box showed a Google example, and two pointers named a
  "Settings → Remote access" pane that lives in System Settings.

## 0.6.20 — 2026-10-09

**Settings has a Permissions tab and a Team & Communications tab.**
- **Team & Communications** holds everything about your agents working together, which used
  to be half of the Agents page:
  - each agent's own provider;
  - how agents message each other (ask me, swarm, democracy or off);
  - free talk and the log of every agent-to-agent conversation;
  - the limits, and who may ask whom;
  - linked teams, and messages with the people on them;
  - the community of machines, new machines and devices without Bento.
- **Permissions** brings the permission settings together:
  - autonomy, applied right away;
  - how content from a web page or an MCP server is treated;
  - a count of what is allowed right now by where it came from, and what waits for your
    review or sits in quarantine, each opening the Permissions app on that tab;
  - the ledger: a new switch that refuses an action whose ledger row could not be written,
    and a check that no row was changed.
- The Agents page keeps your agents: the lead, the specialists, the map, conversation
  history and sharing.
- The toasts for a new machine or a community request open the new tab, and the launcher
  finds both tabs by their words ("autonomy", "ledger", "linked teams", "community").

## 0.6.19 — 2026-10-09

**New machines are noticed, and set up from the one that leads.** A fresh Raspberry Pi with
Bento waits to be set up: it says so on the network when it starts and shows a six-digit code
on its own screen. The machine that leads your community (or could lead one) hears it and
asks: *A new machine turned on: pi-kitchen (Raspberry Pi 5). Set it up?* In *Settings → Agents
→ Community → New machines*, tick one or several, type each one's code, choose what they
become (kiosk, one agent on screen, the agent's name) and press **Enable with an agent**.
Each one finishes its setup, joins the community and thinks with the leader's brain.
- **Zero touch:** make an enrolment key (`bento pool key`), put it on the SD card as
  `bento-enroll.txt` (or install with `--enroll=KEY`), and a Pi carrying it needs no code. Mark
  the key automatic and the Pi is set up the moment it is heard.
- A claim is proven, never assumed: by the code on the new machine's screen or by the key,
  bound to both machines' certificates. Five wrong codes change the code; three changes close
  the door for ten minutes. A keyed machine proves it holds the key too.
- From a terminal: `bento pool discover`, `bento pool enable NAME --code 123456`, `bento pool
  key`, and on the new machine `bento pool wait` (shows the code) or `bento pool enroll KEY`.
- Measured with a leader and three stand-in Pis on one box: all three heard within 4.5
  seconds of starting; the keyed one set up with nobody pressing anything; two enabled
  together in 0.02 seconds; all three members a second later; about 97 MB each.

**Machines without Bento are found, and Bento is installed on them.** Plug in a Raspberry
Pi, it gets an address from your router, and the leader hears it say its name on the network
(mDNS): *raspberrypi joined the network without Bento*. In *Settings → Agents → Community →
Devices without Bento*, **Look at the network** lists every machine on your own network that
answers SSH, with its maker (Pis are known by their MAC address) and an OS hint. **Check it**
logs in and reads what the machine is, changing nothing, and shows the exact command it will
run. **Install Bento there** runs the real installer over SSH with a key made for that one
machine, so it is set up as a member with an agent the moment it starts. Tick *Let this
machine in from now on* and later visits need no password.
- **The SD card road, nothing to press:** on a Raspberry Pi OS trixie card written by
  Raspberry Pi Imager, *Add Bento to a card* (or `bento pool sdcard PATH`) adds the leader's
  SSH key and one first-boot command to Imager's cloud-init files, keeping everything Imager
  wrote. The Pi installs Bento on its first boot and joins on its own.
- How a Pi configures itself from boot, and which road fits which card: `docs/pi-first-boot.md`.
- The password goes to the system's own `ssh` and is never kept; Bento pins each machine's
  SSH key; the scan only knocks on your own private network; every step is a ledger row; there
  is no agent tool for any of it.
- The install doesn't pass `--yes`, which would also install every optional extra (Claude
  Code, Codex…). Found by the live run.
- Measured end to end on one box (`packaging/dev/provision-e2e/install_over_ssh.py`, a real
  OpenSSH server and the real installer): heard 0.3 seconds after it announced itself,
  installed in 39 seconds, a member 4.2 seconds after it started, then reached with the
  leader's own key.

**The voice you set up also hears you, and setup installs what hearing needs.** With
ElevenLabs, OpenAI or Google Cloud set up under Settings → Voice, the kiosk and the wake word
understand you with that same key: no second box to fill. Auto tries whisper.cpp first (nothing
leaves the machine), then the service you speak with, then any other key.
- When nothing can hear, the setup step, Settings and `bento setup` offer both fixes side by
  side: paste a voice key (saved under Voice, so your agents speak with it too), or **Install
  whisper.cpp here**, built in your home folder with its model (Homebrew on a Mac), licence and
  command shown first. Built here from source in 86 seconds.
- `bento setup` also offers the recorder (alsa-utils) it needs to check the wake word over SSH.

**Setup asks about the screen and checks the wake word.** Two new steps in the setup arc,
right after the office:
- **Choose what this screen shows:** the desktop, or a kiosk that listens; and whether only
  your agent is drawn.
- **Wake it with your voice:** press Listen, say "Aria, what time is it?", and this machine
  records you, understands you with its own speech-to-text and checks it heard its wake word.
  The step is ticked only when that really happened. A wake word of your own ("Hey Bento")
  works alongside the agent's name.
- Settings → Appearance → On this screen has the wake word and a **Test it** button, and from
  a terminal `bento face test` records with the microphone (arecord) and checks the same way.
  `bento setup` asks both questions too.

## 0.6.18 — 2026-09-30

**A community of machines.** A few small computers can now work as one. One machine leads:
it holds the keys, lends its brain and splits bigger jobs. Small machines like a Raspberry Pi
join it over a linked team (*Settings → Agents → Community*, or `bento pool`), and the
leader's admin lets each one in.
- A Pi with no key of its own thinks with the leader's brain. Each call goes through the
  leader's permissions and lands in its ledger and Usage. Revoke the one permission letting a
  machine in and it stops.
- Agents share facts with every machine (`remember` with `community`, read with
  `community_recall`). Notes reach every member within a heartbeat or two. Reading them counts
  as outside content, like a web page.
- On the leader, the agent splits a bigger job across the members (`pool_task`). Each piece
  runs on that machine's worker, with its own tools and permissions.
- If the leader stops answering for a minute, the next machine whose admin agreed to lead
  takes over, and the others follow it. A leader that comes back steps down. Measured with
  three real servers on one box: the takeover came 60 seconds after the leader was killed,
  and the old leader stepped down 16 seconds after it was started again.

**One agent on screen, and the kiosk.** *Settings → Appearance → On this screen*, or `bento
face`.
- **One agent on screen** draws only your agent in the Office and the Crew scene. Your
  specialists still work, and their work lights your agent's desk. It's on by itself in Light
  mode, so a Raspberry Pi gets it without being told.
- **The kiosk** turns the machine's own screen into the Office, full screen, with the mic on.
  Say your agent's name and what you need, and the answer is shown and spoken while the agents
  work. Only the screen plugged into the machine shows it; a phone keeps its desktop.
- Speech is understood on the machine, because a Pi's browser can't do it: with whisper.cpp
  if it's installed, so nothing leaves the machine, or with your OpenAI key. With neither, the
  kiosk says what to add.
- When AgentOS is the whole session, the microphone works now. The session's browser refused
  every microphone request, so voice input never worked there.

**Put Bento in the cloud in one click, for free.** Settings → System → Put Bento in the cloud
(or `bento cloud`, or the button in the README) opens Render's free plan with everything filled
in: make a free storage bucket (Backblaze B2 gives 10 GB with no card; Cloudflare R2, Tigris or
any S3-compatible storage work too), sign in to Render with GitHub or Google, type a password,
fill in the bucket, press Deploy. No card. Render's free plan wipes its disk on every restart,
so Bento keeps its home in your bucket, sealed with your password before it leaves the machine:
it saves within two minutes of a change and once more when Render stops it, and brings
everything back on the next start (`bento keep`). Each save writes a second copy and then
switches to it, so the copy before always stays whole. It also visits its own address every ten minutes so missions
and Telegram keep running. A paid plan with a disk, Fly.io and your own server are listed beside
it with their steps and costs, and the hosts that would forget everything are named with the
reason. Once it's up, the same card takes you to pairing it as your standby or moving this
machine there.
- The container now listens on the `PORT` a host gives it, which Render, Fly and others use.
- Restarting a container no longer signs everybody out. The entrypoint sets the password on
  every start, and the same password used to get a fresh salt and so a new session key. A new
  password still signs every device out.

**Shared folders reach every agent and every app.** Reported as "I allow certain folders
and it doesn't detect them". Five things were wrong:
- On a machine with accounts, an admin's share saved fine and then vanished from the Users
  app, because the server's own copy of the machine settings never heard about the save. The
  Terminal read the same stale copy. Every machine setting an admin saves now reaches it.
- A share made with `bento folders add --users ada` reached nobody: accounts are stored by id
  and only ids matched. Names match now, and new shares are saved by id. An unknown name is
  refused rather than saved.
- Claude Code, Gemini CLI and Codex were never told about shared folders and couldn't open
  them. They're now handed each one in their own flags, read-only ones kept read-only where
  the CLI can do that, and told which folders they have.
- The built-in agent's instructions said to work inside the workspace and named no share.
  They list each shared folder and its mode now.
- The Files app, Chat's file chips, downloads and Telegram's file sending knew only the
  workspace. The Files app has a picker for each shared folder, and the rest reach them too.

**Permissions: the holes a review found are closed.** Each was confirmed by running it.
- A tool with no risk level of its own used to run without asking. Now it asks until it
  has one. That covers `run_python`, deleting a skill or a picture, and messaging another
  WhatsApp number or Telegram chat.
- Shell commands that looked read-only but weren't now ask first. Examples: `env rm …`,
  `curl` uploading a file, `wget` saving one, `awk` or `sed` running a command, and
  `sort -o`. A download in the shell now counts as outside content, like a web page.
- An app from the store reaches only the web and a few harmless tools without asking.
  Before, it could run shell commands and Python and read your files.
- The approval card has Allow once, Deny, and Remember for this chat, for an hour, or
  always. Each one is a permission for the one agent that asked. The old "Always allow"
  button wrote a rule every app and agent shared, and switched off the check that follows
  reading a web page. It's gone. Telegram gets a "1 hour" button too.
- After reading a web page, saving a memory, a fact, a skill or an automation asks first.
  Otherwise one line from a page could steer every later chat.
- Paranoid now means it. Anything but reading waits for you. It used to behave exactly
  like Balanced.
- On a machine with accounts, you see and answer only your own approvals. Switching the
  machine off or restarting it, changing the night light and installing Claude Code are
  for admins. The night light's times can no longer carry a shell command.
- `bento grants` lists, adds and revokes permissions from a terminal, and a running
  desktop sees the change at once. `bento audit --verify` and the Ledger's **Check the
  chain** confirm nobody edited the record. Releasing something from quarantine,
  resuming an app and changing what Claude Code may do are now in the ledger too.

**Chatting looks alive while the answer is on its way.** Claude Code sends its whole
answer at the end, so the screen used to sit still for up to a minute. Now the Office
keeps the agent at its desk with a thinking balloon until the reply lands. The reply
shows who is answering, name and face, from the first second. The Office's chat, the
app agent panels and the prompt bar's card show the name and face too. The bubble in
the bottom right only appears for work you can't already see, can be hidden with ✕,
and no longer stretches over the message box. The rings that popped up in the middle
of the desktop on every chat (they belong to the Aura theme) now show only in that
theme, and the prompt bar no longer rises to repeat a chat you can already see.

**Cloud standby: a cloud machine that takes over only while yours is away.** Pair a
second Bento on a cloud machine (Settings → System → Cloud standby, or `bento standby`).
Your machine keeps working as before and sends the cloud a heartbeat every half minute
and a sealed copy of its whole home when something changed. The cloud does nothing with
it. If your machine goes quiet for five minutes, the cloud swaps the newest copy in and
carries on with your missions, schedules and channels. When your machine is back, it
takes the work back before starting anything, and the cloud goes quiet again. If both
kept working while they couldn't reach each other, your machine keeps its own and the
cloud's copy waits beside it for you to choose. **Move to the cloud now** hands over on
purpose, and **Bring it back here** undoes it. Measured with two servers on one machine:
a copy of a small home was 20 KB and took 0.6 s, moving over took 1.0 s and coming back
0.7 s, the cloud took over 84 s after the laptop froze (90 s setting), and a laptop woken
from sleep had the cloud's work back 7 s later.

**Active sync: the cloud a few seconds behind, not ten minutes.** A new switch in
Settings → System → Cloud standby (or `bento standby set --active`). With it on, every change
goes to the cloud as a small sealed update within seconds: each chat message, memories and
facts, missions, agents, permissions, settings, saved passwords and workspace files. A
takeover adds those updates to the last full copy, so the cloud carries on from your last
change. Changes to the machine itself travel too: a Bento update, a new brain, or Claude
Code, Gemini CLI or Codex installed or removed. The cloud lists what arrived and says what
it would be missing. Measured between two real servers: a chat message reached the cloud in
2.2 s, a memory in 2.0 s, a settings change in 4.0 s, a workspace file in 5.9 s. A laptop
killed 3 s after a chat left the cloud with that chat and every table the same. Idle, it
sent nothing and used the same CPU as before (under 1% of one core).

**Shutting down sends the last changes.** A normal shutdown (power off, restart, Ctrl+C)
now sends what changed since the last copy or update before it stops, in either mode. It
waits at most 15 to 25 seconds. Measured: both modes stopped in 0.7 s with the last chat
on the cloud. Closing the lid or losing power still can't send anything, and the guide now
says so.

**Moving to the cloud, tested end to end, and five bugs it found.** A laptop and the real
Docker image were paired and put through every way the work changes hands (switched off,
lid closed, moved on purpose, network split, container restart, two accounts), with every
table of every database compared after each one. What it found, all fixed:
- A new chat on a machine with accounts was filed in the machine's shared database, not
  the person's, so it never showed in their list. Chats now land in their owner's home.
- Restoring a backup onto a fresh machine put the workspace one folder too deep
  (`~/AgentOS/workspace`), because a fresh install had already made an empty `~/AgentOS`.
- After a move, a mission that watches a folder kept watching the old machine's path.
  Mission folders and their permissions now follow the machine, in backups too.
- For the second between taking over and swapping your copy in, the cloud answered from its
  own empty home. It now stays quiet until the copy is in.
- The cloud was named by its container id. It is now named by the address you paired with.
- The Dockerfile's `curl … | sh` hid a failed download until two steps later; it now stops
  at the download with curl's own error.

## 0.6.17 — 2026-09-30

**An independent auditor checks every department's work.** When a department finishes a
task, an agent called auditor checks it before the answer reaches you. It did none of the
work, it sits in no department, and nobody whose work it checks can skip it. It reads what
was asked, what came back, the work behind it and what was put in your Brief. Then it
says pass, concerns or fail, and lists what it found. The verdict shows under the task,
on the department's card (⚑), with the result in chat or on your phone, and in the Run
Inspector. Anything it flags goes to your Brief. It's on by default. Switch it off above
the task board, or with `bento company audit off`, and check any finished task with
**Check it** or `bento company check RUN`.

**See every run of your schedules.** Missions has a new **History** tab listing
everything that ran on its own, newest first: missions, and prompts you scheduled.
Each run says what started it, whether it worked, how long it took and what it said,
with a button to open it (the Run Inspector for a mission, the chat for a scheduled
prompt). Every row in the Schedule tab now shows how its last run went and has a
**Runs** button, and so does each mission on the Run tab. A mission its schedule
couldn't start shows as skipped, with the reason. In a terminal: `bento job history`.

## 0.6.16 — 2026-09-29

**Your company in every scene.** The Crew stage shows one figure per department, and it
steps forward when anyone in that department is working. The Mind draws each department
as one cluster in its colour, with a card for its head, its people and a task button.
The World shows each department as its head, tagged "★ Finance · 3", and the head's card
shows how everyone in the department feels.

## 0.6.15 — 2026-09-29

**Set up your company.** Tell Bento what your business does and it drafts the company:
departments like Admin, HR, Finance, Supply, Sales, Tech and Marketing, each with a head
and two or three staff, every one with a job title and a persona written for your
business. Everything is shown before it's made, and you can untick people, drop
departments or rewrite a persona. Open the Office and press **▦ Company**, or run
`bento company setup "what the business does"`.

**Give a department a task.** Each department has a desk. Tap its card in the Office, or
run `bento company task Finance "…"`, and the head plans the work and hands it to the
staff while you watch. A desk starts switched off, so any step that needs permission asks
you first. The card over each room counts what the department is doing, what's next, what
it finished this week and what's waiting for you, and the Tasks list shows every piece of
work with who did it. Your own agent knows the departments too, and hands work to the
right head.

**Tidier Office bar on a phone.** The buttons scroll instead of squeezing on top of each
other.

## 0.6.14 — 2026-09-29

**A mission that asks while you sleep now waits for you.** When a mission needed a yes at
night and nobody answered, it used to carry on without the step, and the Brief said it had
not waited. Now it pauses where it stopped and the question is in the Brief with Allow and
Deny. Answer from the desktop, your phone, Telegram or `bento brief`, and it carries on from
that exact point, even after a restart. It waits for three days, a newer run asking the same
thing replaces an older one, and Stop in the Run Inspector ends it. Missions show
**waiting for you** while it waits. A mission running on Claude Code, Gemini CLI or Codex
can't pause this way yet, and still skips the step as before.

**Runs cut off by a restart say so.** A run that was going when AgentOS stopped used to stay
"running" for ever. It's marked interrupted now.

**Fewer apps, same features.** Eight apps are now tabs of the app they belong to:
Scheduler and Automations are in **Missions** (Schedule, Routines); Policies, Audit and
Quarantine are in **Permissions** (Rules, Ledger, Quarantine); Memory, Knowledge Graph and
Soul are in **Profile** (Memory, Graph, Soul). Searching for any old name still finds it,
and anything that opened one of them opens the right tab.

## 0.6.13 — 2026-09-28

**Back up your whole machine, and move it.** Settings → System → Backup, or `bento backup`,
makes one encrypted file with everything: every account, memories, conversations, agents,
missions, settings, the passwords in the vault, and your workspace. Restore it on the same
machine or a new one (the first setup screen offers it, or `bento restore FILE`). The whole
file is checked before anything changes, what was there is kept aside rather than deleted,
folder paths are rewritten for the new computer, and afterwards Settings says what still
needs you (Telegram, WhatsApp, linked teams, a local model to pull again).

**Snapshots no longer roll code back by accident.** Restoring a snapshot taken on an older
version brings back its data only, not its program files.

## 0.6.12 — 2026-09-28

**The Mind looks like neurons, and the core talks.** The fibres wander and splay instead of
running as perfect arcs, clusters have branching dendrites and sit where they grew rather than
on a clock face, and the lead's core is a cell body instead of a ball with two orbits. While
your lead speaks, the core follows the actual sound of the voice and sends a ripple out on
each syllable. At rest, faint signals keep travelling the fibres. They're pale and never
light a cluster, so a real event still stands out.

**The World calms down.** Saying you're good at the check-in set the whole team jumping and
throwing stars. Your answer now tints the room, and jumps and stars need a strong feeling of
their own. There's also **Calm everyone down** in the world's menu, and **Calm down** on each
agent's card.

**They smile when they cheer.** A waving or jumping character drew its mouth as a dark bar,
which made the whole team look angry while celebrating. It's a smile now.

**Your words pick the setting.** A world built from "a Japanese kitchen" could come out as the
canal town if the brain picked it. When your words name a setting, that one is used.

## 0.6.11 — 2026-09-28

**A restaurant for the World.** A world designed as a Japanese restaurant used to be drawn as
the canal town, because a restaurant wasn't a setting. Now it is: **The Night Kitchen** is a
small izakaya after dark, with a wooden counter and stools, paper lanterns, noren curtains, a
street window that shows the weather, and a range with steam where your team goes to work. It
has its own feelings (Simmering, Order up, Burnt, Sniffing the fish) and ladder (Dishwasher to
Head chef). A world of your own moves to it when you describe it as a restaurant.

**Scenes dress the team.** Yukata by the canal, spacesuits on the moon base, overalls and a
straw hat in the garden, chef whites in the kitchen. Faces stay theirs and your lead keeps the
gold pin. It's only in the World, and you can say "their own clothes" when you design a scene.

**Smooth characters, and a little more alive.** The World's menu has **Smooth characters**,
which rounds off the pixel steps while keeping eyes and mouths exactly as painted. At rest the
team breathes, blinks at their own pace and leans towards the colleague they work best with.

## 0.6.10 — 2026-09-28

**ElevenLabs lists your voices again.** Settings → Voice said "could not list the voices: 400
Bad Request" under the ElevenLabs key. That came from ElevenLabs' old voice list (`/v1/voices`),
which is deprecated and stops answering once a workspace holds more than 500 voices. The voices
are now read from `/v2/voices` a page at a time, with the old list kept only as a fallback, and
a refusal shows ElevenLabs' own reason.

**Your name no longer appears in Settings' search box.** A key box was a password field, so the
browser took Settings for a sign-in page and filled your saved username into the box before it,
the search box, again every time the pane repainted. Key boxes are now drawn as dots without
being password fields, and the search box is a search field.

## 0.6.9 — 2026-09-28

**ElevenLabs works.** It answered *400 Bad Request* because the lead's voice was one setting
for every engine: a voice picked on OpenAI or on this computer was sent to ElevenLabs as a voice
id. The voice now belongs to the engine it was picked on, a voice from elsewhere is never sent,
a voice your account no longer has is swapped for one it lists, and a refusal reads as a
sentence (out of credits, a key missing a permission, a key not accepted).

**Speak as it answers.** Settings → Voice has a new switch, on by default. Your lead starts
talking at the first sentence while the rest of the reply is still arriving over the socket. On
ElevenLabs (the low-latency Flash model) and OpenAI the sound streams, so it plays while it is
being made. While a search, a page or a colleague takes a while, your lead says what it is
doing ("Reading that page.") so you are not left in silence.

**The Mind: lines between the clusters, and Peace.** A memory or a run that names a person,
place or topic in your knowledge graph is now joined to it, and the strands are bright enough
to read with a hundred memories. **Peace** hides the panels, the names and the prompt bar and
leaves only the mind.

**A calmer lead in the World.** Every chat reply used to count as a finished task, so the lead
was Proud and hopping all day. A plain answer is conversation now; a reply that did something
is a small, capped success; and the same everyday event counts for less each time within half
an hour. Your own worlds can be deleted from their row in the menu.

**Apps and widgets come from the corners.** Scrolling the empty desktop no longer flips to All
apps or Widgets (a trackpad's lightest touch did). The bottom-left corner opens All apps and
the bottom-right opens Widgets; the scroll can be switched back on in Automations → Hot corners.

## 0.6.8 — 2026-09-28

**Free talk: let your agents talk among themselves (experimental).** In Settings → Agents →
Working together → **Let them talk**, pick two to six of your agents, a topic if you like, and
when it ends: 5, 10 or 20 minutes, or 10, 20 or 40 messages, whichever comes first. It also
ends when nobody has anything new to say, or when you press Stop. **Talk only** gives them no
tools at all; **Talk and use their tools** lets them act, and anything that needs you still
asks. A caution says it can cost money, and you tick that you understand before it starts. No
agent can start one: there is no tool for it, only your screen and `bento team freetalk`.

Everything is kept. It gets its own thread in Chat, written message by message as they speak.
The session and every message are runs you can replay in the Run Inspector, and the start and
the end are rows in the audit ledger. Tried live on Claude Code: three agents talked through
"our onboarding loses half of new users on day one", ten messages in two and a half minutes.
The first run found that two agents who kept answering each other held the floor while the
third never spoke, so nobody waits more than a lap of the room now.

**One place to see your agents talking.** Settings → Agents → Working together →
**Agent-to-agent talk** lists every time your agents talked to each other: free talks,
huddles and one agent asking another, each with Open in Chat and Replay the run. In a
terminal, `bento team log`, and `bento flow events <run>` prints a free talk in full.

**A voice for each agent.** With voice on, or in Jarvis mode, huddles, free talks and one
agent asking another are heard as well as read, each agent in its own voice (your lead keeps
the one you chose). Lines are queued instead of cut off, so your lead's reply comes after the
room. In Jarvis mode you can call a huddle out loud: "at researcher, at writer, should we
launch on Friday?" reaches the chat as `@researcher @writer …`. Settings → Voice → **Each agent
speaks in its own voice** turns it off.

**The Mind: see your agents' minds and how they connect.** A new desktop scene (Settings →
Appearance → Scene → Mind). Your lead is a glowing core, and around it sit Memory,
Knowledge, Missions and one cluster per specialist. Every memory, entity, mission, skill
and run this week is a strand from the core; facts in the knowledge graph connect the
entities, a mission is wired to the specialists on its roster, and two specialists who
talked this week are joined by an arc. A spark runs out along a strand only when something
runs. The core listens, thinks and speaks with Jarvis, which uses it as its orb here. Side
panels show the week, what it holds, your Brief and the team, and **Tell me** has your lead
say them aloud from the same numbers. `bento mind` prints the same picture in a terminal.
0.4 to 0.8 ms a frame, at most 30 frames a second, none while covered.

**Pick the voice engine.** Settings → Voice → Voice engine: this browser (still the
default), this computer (`say`, `piper`, `espeak-ng` or Windows' own voices, offline and
free), or ElevenLabs, OpenAI or Google Cloud with your key. Every agent keeps its own voice
on every engine, lines are cached so a replay costs nothing, a key is never shown back, and
an engine that cannot answer falls back to the browser and says why. `bento voice` shows,
sets and tries it from a terminal.

**Update from another branch, and take an update back.** When this copy is on another
branch than the one updates track, Settings → System now offers **Switch to that branch and
update** instead of only Check now. Every update is recorded, and **Roll back to
<version>** (or `bento update --rollback`) puts the checkout, its branch and the tracked
branch back where the last update found them.

## 0.6.7 — 2026-09-27

**The World: your agents with feelings (experimental).** A new desktop scene (Settings →
Appearance → Scene → World) where your team lives in a small 3D place and feels what
really happens to it. A step the rules refuse makes an agent flustered, with a tantrum and
papers flying. Waiting for your yes makes it pace. Finishing a task makes it proud, and
helping a colleague makes it wave. Tap anyone to see why they feel the way they do.

Three worlds are built in and each has its own feelings and its own way to grow:
- **Lantern Canal**, a canal town, from Deckhand to River sage;
- **Kestrel Station**, a moon base under a blue planet, from Cadet to Station legend;
- **The Wild Garden**, where the flowers grow with the team, from Seed to Old oak.

You can also describe your own world in a sentence and your machine's brain builds it.

Once a day your lead asks how you are, in that world's voice, and answers you. Tick
**Agents feel it** and each agent is told how it feels before its work, and your lead hears
how you said you are, which changes their tone and approach but never the rules. Your "no"
and your hard days only ever make your agents gentler; no world can make them sad about
it.

All of it lives in the scene. Pick another scene and it goes to sleep: nothing is felt,
nothing is told to any agent, and nothing shows anywhere else. It comes back when you
return. Tried live on Claude Code: a real refusal made the researcher throw its tantrum, the
lead answered "choppy, big launch tomorrow" in the canal's voice, and a world was built
from "a night bakery where the bread rises at 3am".

**And it looks like a place.** The canal is a town at the head of a waterway, with timber
houses, a vermilion bridge, a pagoda, willows and cherry trees. Lanterns hang over the water
and each one's light streaks across it at night. The sky follows the real hour with its sun,
moon, stars and drifting clouds. Kestrel Station is a moon base under a blue planet, with
habitat domes, a comms tower and a rover, and busy agents fly shuttles over it. The garden
is a pond in a clearing with stone lanterns and fireflies. Each agent wears a mood
crystal that goes from green to red with how the feeling sits, and each feeling has its own
effect: steam for a tantrum, a rain cloud for gloom, Zs for dozing, hearts, stars and a sweat
drop. Tap a person to open their card.

Measured on software rendering (SwiftShader, 1440x900 at half resolution): the canal town is
drawn in 182 calls, because its static parts are merged (1,086 without that). A frame costs 182
to 207 ms, where an empty scene costs 111 to 128. So software rendering and phones get a lighter
version: no shadows, cheaper water and sky, and 5 frames a second at rest instead of 12.

**Design how a world looks by describing it.** Under **Design this scene** in the world's
menu, say how you want it ("a snowy night with a pink sky and blue lanterns", "no boats") and
the AI redraws it: the time of day, the weather (rain, snow, petals, fireflies), the colour of
the sky, water, ground and lights, and which things are in it. It works on the built-in worlds
too, and a second description changes only what it names. **Undo** puts back the look before,
and **Original look** returns a built-in world to how it shipped. There are no pickers, on
purpose: you describe it and the AI designs it. Tried live on Claude Code on all three
settings. A designed look costs the same to draw as the original, within the noise of the
measurement.

## 0.6.6 — 2026-09-27

**Claude Code, Gemini CLI and Codex can work on one team.** Any agent can now be pinned to
one of the installed agent CLIs instead of a provider model: "Gemini CLI · gemini-2.5-pro" in
its Brain picker, or `bento team set researcher gemini-cli/gemini-2.5-pro`. It answers on that
CLI whatever your lead runs on, with this OS's tools and permission gate, so a lead on Claude
Code can hand research to a specialist on Gemini CLI and have one on Codex check the code.
Gemini CLI and Codex now also get your team in a chat (`delegate` and `huddle`), and Gemini
CLI can run missions, with its own tools switched off. Codex can't run a mission: its
built-in shell can't be switched off, so a Codex specialist on a mission runs on the
machine's brain and the run says so. Each CLI's setup was checked against the real one:
Gemini CLI reported the bridge "Connected", and Codex asked it for its tools.

**Democracy mode: the team votes, and 2 of 3 decide.** A fourth setting for how your agents
work together (Settings → Agents, or `bento team talk democracy`). The steps swarm lets
through without asking go to a vote instead: your lead and two other agents, on different
brains where they can be. A majority decides, the team's reasons come back when it says no,
and you're asked only when there aren't enough agents to hold a vote. A vote never decides
anything that must be yours, and every vote is in the ledger. Huddles end with a vote on the
last thing said, and the card shows whether the team agreed. Tried live on Claude Code: a
huddle ended "agreed, 2 of 2", and a hand-over went through 3 of 3.

**Chats keep their context when Claude Code answers.** In an app's agent panel, "write a ppt
for it" could come back as "I don't know what 'it' refers to", right under the answer it
meant. Claude Code only remembers the turns that ran in its own session, and a conversation
can hold others: a turn you stopped, an answer from another brain before you switched, a
specialist you asked by name. Now whatever the session did not see is sent along with your
next message. If the session is gone entirely, the turn starts a fresh one with the
conversation so far instead of failing. Telegram and WhatsApp keep their sessions across a
restart now too; they used to forget every thread when the server restarted. And an AgentOS
started from inside a Claude Code terminal no longer has every chat written into that
terminal's own session.

**The lounge has regulars.** A security guard reads the paper in the armchair, and a pet
sitter plays fetch with the office pet. The dog brings the ball back. A cat bats its yarn
back. Neither of them is an agent, and neither wanders about.

**The launchers find places inside apps.** Typing "channel" in the prompt bar gives
Settings → Channels, "flow" or "workflow" gives Missions → Build → Flows, "api key" gives AI
providers, "mail" gives Accounts. Enter opens that pane. The app wall's search finds them
too. The wall also matches app names properly again: it had been reading each tile's icon as
its name, so a title only matched through the app's id or description.

**A huddle started from an app's agent panel shows up in that panel.** Asking two agents a
question from the Office's chat moved them to the meeting table, but the panel itself stayed
empty until the end. The turns now appear there as they're said, ending with the vote.

**A reloaded Claude Code answer keeps its paragraphs.** When the answer had a tool call in the
middle, the saved text ran the two halves together ("…for you.Here are…"). The chat boxes'
placeholder text is also short enough to fit now.

**A new README, with new pictures.** The front page now covers the whole OS as it is today:
the Brief, Missions, a team across Claude Code, Gemini CLI and Codex, huddles and democracy,
the Office, accounts and the vault, linked teams, the terminal and the Linux session. Every
picture on it was taken from a running machine this week, and the eleven translations were
redone from it. The docs index and Getting Started were brought up to date too.

## 0.6.5 — 2026-09-27

**Settings says less.** Every setting now has one short line under its name. The rest is
behind an ⓘ beside it: hover, click or tap to read it. The wording is plainer too. Appearance
went from about 2,500 characters on screen to under 600, and System from 1,900 to under 700.

**Files your agents make can be opened from where you read about them.** A reply that names
a file gets a card with Open and Download. Telegram and WhatsApp send the file after the
reply. The Office has a filing cabinet listing everything your agents made, and `bento files`
does the same in a terminal. Turns answered by Claude Code, Gemini CLI or Codex now save into
your own workspace, where the Files app looks. They used to go to the machine's shared
folder, so a deck could be made and still be missing from Files.

**The Office's rooms mean something.** Specialists working on the same mission at the same
time meet at the meeting table. An agent waiting for your approval walks to your agent's
office with its hand up, counting the minutes. A step that failed or timed out leaves a red
sign under that agent's desk.

**Swarm means your agents work together without asking.** In Swarm mode your agent now hands
tasks to your specialists and pulls them into huddles without an approval card. Agents on a
linked team, starting a mission, and scheduled or webhook runs still ask. A specialist you
blocked in Permissions stays blocked.

**Deleting an agent removes its permissions.** "Allow & remember" lasts until you revoke it,
and that used to include outliving the agent: a new agent created later under the same name
inherited what you had allowed the old one. Deleting an agent now revokes what it was given
and who could start or ask it, and says so in the ledger.

**The Run Inspector tells you what happened.** Open a mission's run and you see when it
started, what started it, how long it has been going, and whether it is waiting for you. The
runs before it are dots you can step through. Below that is the run as a story with faces:
who was handed what, the tools they used, what they asked each other and what came back.
Questions between agents are now saved with the run, so a replay shows them too.
`bento flow events` shows them as well.

**The Office moves when work moves.** When your agent hands a task to a specialist, it gets
up, walks the work over and comes back. When the task is done, the specialist walks the result
back. Tap an agent and it hops and answers in its own voice. The whiteboard shows everything
running at once, and your agent gets a ×2 badge when it is in two chats.

**The Office can be your desktop.** Settings → Appearance → Scene → *Office* draws your office
under the greeting, behind your windows. Opening the Office app takes it over, and closing the
app gives it back.

**Full screen no longer blanks the Office.** On a large Retina screen the Office could come up
empty in full screen. It now steps its resolution down past a size where WebKit stops drawing,
and one bad frame can no longer stop it for good.

**Updating from the desktop installs dependencies again.** It failed with "No module named pip"
on installs made with uv. The updater now finds uv where it installs itself, falls back to pip
after setting pip up, and says what each attempt reported if all of them fail.

**Your agent's face is the mark** in the corner of the setup wizard and the menu bar, in place
of the triangle.

**AI providers suggest this month's models.** The suggestions come from a dated list checked
against each provider's own pages, refreshed every release. Your saved models are never
changed. The list only fills a new install and the picker's suggestions.

## 0.6.4 — 2026-09-26

**The approval card for a hand-over can always be found.** Asked from the prompt bar and then
opened in Chat, a hand-over said "waiting for you to approve delegate" with no card anywhere:
*Open in Chat* closed the prompt bar's answer card, and the approval card went with it. A
waiting card now checks every second that it can be seen. It is drawn in Chat when that
conversation is open, and floats top right otherwise, including when a window covers it. The
waiting line has a **Review** button.

**The agent editor opens at once.** It waited for every AI provider to list its models before
drawing. It now opens straight away and fills in the Brain list when it arrives. The providers
are asked all at once, and the list is kept for a minute. Measured with four providers that
each take 2 seconds: 8.35s on every open before, 2.0s the first time and instant after.

**＋ New agent is at the top of Settings → Agents**, in the list's header, instead of after the
last agent's card.

## 0.6.3 — 2026-09-26

**Gemini CLI and Codex can be the brain, like Claude Code.** Settings → AI providers offers
both with their licence (Apache-2.0) and the npm command, installed into your own account.
Each signs in with its own account (`gemini`, `codex login`) and answers chat, the prompt bar,
app panels, Telegram, WhatsApp and scheduled turns. Replies are labelled with who answered.
The folder and tools in Settings → Executors bound them too. Neither has a spend ceiling, and
the envelope says so. Missions and hand-overs to your specialists still need Claude Code or a
provider model, and the screens say that before you try. Choosing Hermes or OpenClaw used to
run Claude Code under their name. They are now listed as detected, not offered as a brain.

**Build a mission by describing it.** Missions → Run has *✦ Describe your own*: say it in a
sentence, and a draft appears switched off. It shows when it starts, who is on it, and
everything turning it on would allow, in plain words. *Turn it on* or *Open in Build*.
Drafting missions and agents now works on whatever brain the machine runs on. On Claude Code
it used to say "no model configured".

**A better agent editor.** ＋ New agent (Settings → Agents, Missions → Build → Agents) now shows
the agent's face and name, three named steps you can jump between, a full-width *Describe it*
box first, trust as three plain choices, and Save on every step. On a phone it fills the
screen. A refused save is said, and the editor keeps what you typed.

**Draft it now drafts the whole agent: persona, look and skills.** Describe the agent in a
sentence. The brain writes its persona (shown large, and editable), picks a face that fits the
job (shown before you save, with a box to redesign it), ticks the installed skills it should
follow, and proposes up to two new skills when the job needs know-how nothing installed covers.
Each proposed skill shows its full text, which you can edit, and is created only if ticked when
you save. A skill you already have is never replaced. From a terminal:
`bento team draft "someone who files the invoices that arrive"`.

**An approval you can always reach.** When a card waits somewhere hidden (the prompt bar's
answer, another chat), a copy floats top right. The toast has *Review*, and the "waiting for
you to approve …" line opens the card. A hand-over to a specialist used to wait five minutes on
a card nobody could see.

**Questions from the prompt bar are kept.** Each new question starts its own thread in Chat,
titled with what you asked, under *From the prompt bar*. They used to go into one thread
called "Desktop".

**Standing work becomes a mission.** "Watch my Downloads folder" in chat makes a mission,
switched off until you turn it on, even with Claude Code as the brain. Before, it could set up a
background job this OS could not see or stop.

**Where did the Office go?** Removing an app from the dock now says the Launcher still has it,
with *Undo*.

## 0.6.2 — 2026-09-26

**Your lead hands work to the team, whatever its brain.**
- Ask for a job one of your specialists was made for ("build me a tool" with a toolsmith on
  the roster) and the lead hands it over, then tells you what they did. It is now told who
  its specialists are and what each is for.
- This works when the brain is Claude Code: a chat turn forwarded to it can now reach your
  specialists (`delegate` and `huddle`), each hand-over checked and recorded like any other.
  The same from Telegram and WhatsApp.
- `@toolsmith …` always goes to the toolsmith, and `@a @b …` always starts a huddle. With
  Claude Code as the brain, both used to be answered by Claude Code itself. WhatsApp now
  understands `@name` too.

**Change an agent's look from its own card.** Settings → Agents has a *Look* row on every
agent and on your lead: *Change…* opens the character editor, *✦ Describe it* opens it on
the describe box, and the face on the card does the same.

## 0.6.1 — 2026-09-26

**After an update, everything works — for everybody on the machine.**
- **A page never talks to a server older than itself.** A pull puts the new desktop on disk
  at once, but the running server is still the old code. It now keeps serving the page it
  started with and says *an update is installed but not running yet*, with **Restart now**.
  This is what made the Office say "could not load", left Executors and the agents map on
  "loading…" and hid "＋ New agent" after an update. Any pane that still cannot load now
  says why, and Agents keeps its New agent button.
- **Every account is brought up to date**, not only the one that signs in first:
  `bento update` runs `bento migrate` in a fresh process over the machine's home and every
  account's, one line per home, and the server does the same at start.

**The Office, everywhere you are.**
- On the **home screen** (your crew's faces, one tap) and in the **dock**.
- **Settings → Appearance → Office**: the style, the name, the pet, and **Describe it**.
  "A cosy greenhouse called The Nursery, with a dog" is designed by your agent, with Undo, and
  when no brain answers the words are matched and it says so. The same box is in setup and
  in the Office's Design, and it works when your brain is Claude Code.
- **Snap** sends the office right now, as a picture, to Telegram or WhatsApp.
- **WhatsApp gets pictures too**: `/office`, and a comic strip after a turn in which agents
  talked, on the Cloud API and on a linked device alike.
- **Visit a linked team's office**: their style, their lead and the agents your link may ask,
  and nobody else. **Ask** beside one opens Chat with the question addressed. Linked teams
  also stand at the edge of the Crew scene and have a chip on the home screen.

**The terminal can do all of it.**
- **The TUI asks who you are** on a machine with accounts (it used to show empty tabs and
  "no model"), shows your own agent, and signs out with Ctrl+O. It has an **Office** tab
  (`o`) with Snap and Describe it, and **Start over** in Config.
- `bento office design / snap / picture / visit`, `bento setup --again` (walk setup again,
  nothing deleted) and `bento reset` (factory reset, with a typed confirmation and the server
  stopped).
- The desktop's Factory reset now says when it was refused instead of reloading as if it had
  worked.

## 0.6.0 — 2026-09-26

**The playground everywhere.** The Office's comic look now appears wherever your agents
work, not only in the Office app:
- **Chat, every app's agent panel and the prompt bar** get a *play strip* while a turn runs:
  - the faces of whoever is working on it;
  - a "!" when work lands on somebody;
  - a comic burst per tool call;
  - a balloon when one agent asks another.

  When the turn ends, the strip stays as a record of who took part. Agents talking in Chat
  are comic balloons, and an app window the agent changes gets the same burst.
- **Telegram gets pictures.** When agents talk during a turn you started from your phone,
  the reply is followed by a comic strip of the exchange, drawn in your office's style with
  the same characters, with every word in the caption. `/office` sends the office right now:
  who is in which room and who is busy with what.
- **Setup creates your crew and your office.** A new step, *Meet your crew and set up the
  office*, gives everyone a character (tap for a new look) and lets you pick the office's
  style and name, with a preview of it before it's saved. `bento setup` walks the same
  step, and `bento office` now also says who is at work right now.

The pictures are drawn with the Python standard library and a pixel font of our own, so
nothing new is installed. (`docs/office.md`.)

## 0.5.0 — 2026-09-26

**Every agent is a brain, hands, permissions and skills, and Settings has one place for each.**
- **AI providers** holds the brains: cloud keys, local models, and the AI agents installed here
  (Claude Code, Hermes, OpenClaw).
- **Executors** now means hands. An executor says what an agent can reach: which tools, which
  folders (read-only or read-write), which web addresses and which MCP servers. It is a ceiling
  the gate checks before any permission, so no grant reaches past it. `default` is what every
  agent had before, and `read-only` is built in.
- **Agents** holds your lead agent and every specialist, with their brain, hands, permissions,
  skills, missions and who they may ask, plus a map of all of it. Tap an agent on the map to see
  only its lines. Every change is recorded.
- From a terminal: `bento agents` (and `bento agents map`) and `bento hands`.
  (`docs/agents.md`.)

**A modern look, on by default.** The immersive experience is now the default, over a new theme,
**Nova**: deep ink, an electric indigo-to-violet accent, the Geist typeface, softer corners and its
own wallpaper. **Themes → Build a theme** builds your own look and feel, previewed live:
- a palette generated from three colours, with its contrast checked out loud;
- corners, depth, glass, font and text size;
- a wallpaper made from your colours.

**The Office: watch your agents work.** A new app draws your agents as a comic-strip office.
Your agent sits in the corner office, each specialist has a desk in a department, and there
is a meeting room and a lounge. Everything in it moves because something really happened:
- a paper flies to a desk when a mission or your agent hands out work;
- a monitor lights up and a comic burst names each tool call;
- an agent walks across the office to ask another one something, then walks back after
  the answer;
- a huddle gathers round the meeting table.

The chat is on the right. **✎ Design** changes the style (seven, from Pop comic to Space
station), the departments and who sits in them, the shared rooms, the decor and the pet. You
can also ask your agent to redesign it (`set_office`). `bento office` shows the plan in a
terminal and edits it there. (`docs/office.md`.)

**Toasts and panels that read at a glance.** A toast now shows what kind of news it is — done,
warning, failure or just information — with an icon, a ✕ and a bar that runs down while it waits;
hover holds it, and a failure stays twice as long. The notification centre is a stack of cards
that says "all caught up" when it is empty, and every control-centre tile has an icon and says why
when this machine cannot offer its control. On a phone a toast is the full width of the screen.

**A team, not a single agent.** Each specialist can answer on its own AI provider
(Settings → AI providers → Team, `bento team`). Several can talk in a **huddle**.
One can ask another mid-task through a permission **matrix** that you fill in, or
through **swarm**, which opens the empty cells. Every character, your own agent
included, has a face drawn from a stored recipe. Your agent is the lead, in a
blazer. You can describe a look in words and have AI design it, and Undo puts back
the look it replaced. (`docs/team.md`, `docs/desktop.md` → Characters.)

**Linked teams.** Link with another Bento over mutual TLS, or with another account
on this machine. One side asks, the other approves, and both screens show the same
six digits. Your agents can then ask theirs (`analyst@office`), each answering under
its own side's permissions. The people on both sides can write to each other in
Team Chat, which no agent ever reads. A link grants nothing by itself: not even
names, and never a way to act on the other machine.

**A question from somewhere else can never change something without a person.**
A linked team's question, a web page or an email marks the run as untrusted. From
then on, every step that would change something asks a person, at full autonomy
too. When nobody can be asked, the answer is no. The one exception is a narrow
**standing permission** you give a linked team: one agent, one action, one folder
(`bento link let`).

**Missions can use an agent on a linked team, and that team keeps its own record.**
A scheduled mission can list `analyst@office` on its roster. Office records the
mission on its side, can see how often it asked, and can stop it
(`bento link missions`, `bento link stop`).

**The version number moves with the code.** Every change that ships raises
`agentos/VERSION`. Pull requests are checked, and a push that forgets gets a patch
bump from CI. `bento update` and Settings now show the build next to the number
(`0.5.0 (d2717b0)`), so an update never looks like it did nothing.
(`bento version`, `agentos/versioning.py`.)

**Your agent is now something you can share — and fork.** `bento agent share`
(GUI: Settings → Agent) packages the agent you shaped — skills, teammates, flows,
the apps you tick, MCP server shapes — into one `bento.agent.json` anybody can
fork; publish it in a repo under the GitHub topic `bento-agent` and it resolves
as `owner/repo[@ref]` across two CDNs, like apps. The vital rule is structural:
the bundle is built by whitelist (memory, conversations and the knowledge graph
are never even read), MCP credentials become `<YOUR_KEY>` placeholders, webhook
secrets are stripped — and then a leak scan runs over the finished bytes anyway,
and anything key-shaped REFUSES the export with no override flag, because a
shared credential cannot be unshared. The soul is opt-in and its full text is
shown before you publish; shipping each app is a per-app checkbox. A fork is the
flows rule applied to a whole agent: everything lands disabled, ZERO permission
rows are written (`grants_written_now: 0` on the consent screen is the design),
nothing of yours is overwritten, and the bundle's permission list is disclosure
— the ceiling enabling everything would reach — computed by the same
`flows.declared_grants` the editor uses. Integrity and identity ride the app
registry's rails: SHA-256 checksum, optional Ed25519 signature from the same
`bento registry keygen` key, and first-fork TOFU pins where `changed-key` is
the loudest alarm. (`agentos/agentbundle.py`, `docs/agent-sharing.md`.)

**And sharing has a second intention: hosted, not published.** A published file
is a copy the taker owns forever; `bento agent host --on` is the other
arrangement — "it stays with me, take it". The machine serves its share through
an authenticated MCP door (`POST /api/agent/mcp`, two tools: `agent_card`,
`fetch_agent`), so a peer — another Bento with `bento agent fork http://host
--key …`, or any agent that speaks MCP — always takes the CURRENT agent, built
fresh with the leak scan running on every single take. Minting a key (`bento
agent peers --add`, shown once) writes a real `peer:<name> may agent.share`
grant; every take is a PDP decision in the ledger, and the arrangement ends two
ways that both work: revoke the key, or revoke the grant in Permissions. A peer
principal is denied everything else by default at the policy layer. Three
refusals carry three sentences — unknown key, revoked, and expired ("rotate it
— this is not a leak") — and a guess flood is held in memory before any work
happens, the webhook's rule.

**A fork now ends on an arrival, and the wizard offers forking on day one.**
Every import closes with the same two answers on every surface — WHAT CHANGED
(by name, with each kind's caveat: flows disabled, MCP off with placeholders)
and WHAT DID NOT (your memory, your keys, your brain, your identity, 0
permissions written, collisions kept) — plus a "Test it — start chatting"
door that prefills a first question in Chat without sending it. One
computation (`fork()["arrival"]`) feeds Settings, the CLI and the new
first-run step **Start from a shared agent** (browser wizard and `bento
setup`), where a fork can tick several later steps at once because what it
brings satisfies their probes. Fixed alongside: a forked app now appears in
App Studio and the launcher immediately — the fork route broadcast an event
the desktop never listened for, so the app existed in the store while every
pane showed stale until a full reload.

**OpenClaw plugins install through this OS's review.** OpenClaw has been an
executor here for a while; it could not be extended. Its plugins — tools,
providers, channels, hooks and MCP servers — now install through `bento openclaw`,
Settings → Executors, or the agent, all reading one module (`agentos/ocplugins.py`)
so there is one scan, one consent screen and one set of permissions however you
arrive. An install lands DISABLED and holds nothing; enabling is the act of
granting, and it is confirmed every time, at full autonomy included. The agent may
install and may not enable, exactly as with flows.

What that adds: a deterministic scan of the plugin's own `openclaw.plugin.json`,
which names the tiers whose point is to sit in front of something — host-trusted
pre-tool policies, tool-result middleware, in-process Gateway dispatch, a claimed
`memory` slot, conversation hooks; real `grants` rows, where revoking the
enablement makes AgentOS disable the plugin; trust on first use, so a plugin that
changes origin or grows capabilities is held rather than upgraded — measured
against the verdict you consented to, because `openclaw plugins update` run in a
terminal never passes this screen; and the ordinary quarantine list, with the
ordinary once/forever/deleted release.

What it does not add, said plainly: an enabled plugin runs inside OpenClaw's own
process, and nothing here can refuse an individual call it makes. AgentOS gates
the lifecycle and enforces enablement; that is the whole boundary.
`docs/openclaw-plugins.md` says the same thing to a user, and AgentOS still ships
no OpenClaw installer — a machine without the CLI gets one honest sentence rather
than a pane of dead buttons.

**A compatibility gap is now a fork, not a dead end.** Every install and enable
screen — CLI, desktop, agent — first states what will NOT work on this machine,
from one computation so the sentences never differ by surface, and then offers the
other road: have AgentOS rebuild what the plugin declares out of its own parts —
MCP servers, flows, skills — where every call is already behind the permission
engine. A disclaimer whose only way forward is Proceed is a formality people learn
to click through, so there are always two.

The plugin's manifest is the specification, and three rules keep the port honest.
The brief is DERIVED, never invented: everything traces to something the manifest
declares, and a manifest that declares nothing produces no brief and says so
rather than guessing what the plugin probably does. A port is a proposal —
everything it writes lands disabled, so porting cannot become a way to acquire
permissions without being asked. And the agent checks its own work against the
same brief it was built from (`bento openclaw verify`), item by item, reporting
reachability and saying plainly that reachability is not behaviour.

`ocnative.MAPPING` is the table of OpenClaw concept → Bento primitive, and its
most important rows are the ones with no target: trusted tool policies, tool-result
middleware, providers, channels, the memory slot and in-turn hooks are reported as
not portable rather than approximated onto the nearest thing that compiles.

**`bento openclaw report` is the document you sign off on, and it has ONE name.**
The same report is printed by the CLI, by `GET /api/openclaw/plugins/{id}/report`
and by the agent's `openclaw_report` — a second name for it would be how two
surfaces end up describing one thing differently. Four parts: what was ported and
is reachable, what is still to build, what cannot be carried at all *and what
losing each of those costs you*, and three ways forward. A list of names with no
consequence attached is a list people skim, so every unportable row says what it
means — "any budget rule it enforced is gone; write it as a grant in Permissions
instead, where it applies to everything and not just this plugin". It ends in a
proposal, never a verdict: build the rest, continue as it is, or keep the original
running. Continuing as it is is offered unconditionally, because a partial port
covering what somebody actually uses is a fine place to stop.

**Licensing asks twice, and the answers differ.** Installing a plugin is RUNNING
it, which is what a licence is for and needs nobody's permission — only a missing
or proprietary one stops you. Porting has the agent write new code doing the same
job, which for copyleft raises a derivative-work question, so that path demands an
acknowledgement (`--accept-licence`) the install path does not. Conflating them
would either nag on every install or stay silent on the one that matters. The
classifier is a table rather than a regex, because AGPL is not GPL is not LGPL;
`OR` takes the best branch and `AND` the worst; and no declared licence is never
softened into "probably fine" — with no grant the default is no rights. AgentOS
states the licence and what a port actually reads, and says out loud that it is
not legal advice.

### 0.3.0 — several people, more places to work, and one brain to choose (2026-08-17)

**Several people on one machine.** Accounts are isolated by DIRECTORY, not by a
WHERE clause: each has its own `~/.agentos/users/<id>/` with its own database,
config, workspace and assets. Two files cannot leak into each other, which is the
whole argument — one forgotten filter among ~250 query sites would be somebody
reading a colleague's memory. Sign-in is one signed cookie everywhere (desktop,
phone, API), the tools refuse another account's home, and `run_command` and the
Terminal run in a per-account jail that fails closed if it cannot be built. A
machine with no accounts keeps using exactly the files it always used.

**The agent can work in more places, and an admin decides which.** Safe folders
are shares: a path, who it is for, and whether it carries read or read/write. They
are allocated in the Users app, and adding a root as writable says what that
means before you agree to it. `bento folders` is the same thing over SSH.

**A stranger reaching a channel is recorded, and can be let in.** An unregistered
Telegram or WhatsApp sender is logged with who they were and what they wanted
rather than silently dropped, and an allow-list lets specific people talk to the
bot without making the channel public.

**The brain is one choice.** Which executor answers and which of ITS models it
runs on, in one control and one write — local providers, cloud providers, Claude
Code, Hermes, OpenClaw, each carrying the models it can actually wake up. The top
bar states the pair at all times. An executor that is not installed is listed with
its licence and, where AgentOS knows a truthful command, an offer to install it.
`bento brain` is the headless face; `bento doctor` reports the pair.

**The surfaces are stitched.** The prompt bar's thread is a real conversation from
the moment you press Enter — visible in Chat, openable, and honest about waiting
its turn. A turn that builds an app or writes a workflow offers the door to it in
App Studio or Workflows, and the button selects the thing rather than dropping you
in an empty app.

**Updates tell the truth.** "Up to date" used to be a claim about a version file
somebody edits at a release, so a machine could sit twenty commits behind the
branch it tracks and be told there was nothing new. The check now asks git as
well: how far behind, which commits, which branch this copy is actually on. The
ledger of what arrived comes from the commits themselves.

**Everything a principal does is in the ledger, and the ledger can be
fail-closed.** Audit rows are hash-chained with the acting account, `audit_verify()`
finds the first edit or deletion, and nothing user-reachable deletes them. Apps run
in opaque-origin iframes so an app's `fetch` cannot forge the desktop's origin, and
a rate ceiling now catches a patient loop as well as a tight one.

**Findable failures.** `bento log` prints the OS-level log for the Bento process
with its errors, and the desktop bundle is parse-checked in CI — one syntax error
used to take the whole desktop out while the server and the tests looked healthy.

### 0.2.0 — it tells you what it is doing, and it keeps up to date (2026-08-10)

**You can see what it is waiting on.** Every surface that showed a turn in
flight said the same three words for however long it took, so a model thinking
and a run that had died looked identical. One shared record now drives all of
them — the chat row, the copilot panels, the omnibar, the presence bubble, the
voice overlay — with the live step and its age. Open tool calls age in place
(`running · 2m 14s`) and keep their duration when they finish. Sending from a
copilot panel is acknowledged immediately instead of at the server's reply.

**Agents that build agents, with consent.** The chat can now define a specialist
(`create_subagent`) when none fits, and starting one asks once per agent — the
card names the model, the budget and the exact tools and skills it would hold.
Defining grants nothing; the first use is what asks. Nothing but your own agent
may define one, and an agent may never start or define another.

**Telegram is an admin console.** `/agents`, `/run`, `/flows`, `/flow`,
`/model`, `/tools`, `/logs`, `/perms` — owner only, published as Telegram's own
command menu, and every command that acts goes through the same permission gate
and approval buttons as the desktop.

**It answers questions about itself.** The manual is in the retrieval index and
the Docs app has an ask box; the reply cites the page it came from.

**Providers are asked what they can run.** Model lists were static config, so a
working OpenAI-compatible endpoint appeared to have none. They are fetched now,
`llama.cpp`'s bare host URL resolves, and models that cannot chat (embedders,
image, speech) are no longer offered as choices that fail on first use. Choosing
a model in Settings or the Model Manager takes effect immediately.

**Updates.** `agentos/VERSION` is the one place a version is written. AgentOS
checks for a newer one on its own and asks; installing pulls, verifies against
the test suite, rolls back on failure, restarts the service and reloads the page.

**A reload no longer costs you the desktop.** Which windows were open, where,
minimised or maximised, and any unsent message come back after a refresh — which
is what makes an update safe to accept while you are working.

### Scroll the tiles and the deck becomes the wall (2026-08-08)

The app deck was a strip you could only ever see all of by making the window
bigger. It is now the near edge of a stack of three surfaces, and one gesture
moves between them:

        All apps        ← push up
        the desktop
        Widgets         ← push down

A wheel, two fingers or a swipe **up** over the tiles — or over bare wallpaper —
opens **All apps**: every group on one grid of equal columns, bigger icons, the
machine's own applications no longer capped at fourteen but laid out in full
across the width, and **the caret already in a search box**. Typing filters the
whole wall in place — the omnibar's own ranking, so a name typed here and the
same name typed in the prompt bar cannot disagree — Enter opens the top hit, Esc
clears the query before it closes the wall, and a search that matches nothing
offers to ask the agent instead of showing an empty screen.

Pushing **down** instead opens **Widgets**: every widget you have, wherever it is
pinned and whichever desktop it is on, as live cards with the app's own widget
page inside. Tabs cross between the two faces without going back through the
desktop. `Ctrl+Shift+↑` / `Ctrl+Shift+↓`, and either as a hot corner, for people
who would rather not gesture.

Four details are the whole feel of it:

- **The strip scrolls itself first.** The gesture only fires once the deck is
  already at the end it is being pushed past, and only for a push that adds up —
  otherwise one stray trackpad notch would flip the desktop inside out.
- **Tiles arrive rather than appear**: a single capped left-to-right sweep, so a
  hundred and thirty apps still land in under half a second, and nothing at all
  moves under `prefers-reduced-motion`.
- **Filtering hides tiles in place rather than re-rendering**, because
  re-rendering takes the caret out of the box on every keystroke.
- **The wall is not chrome.** It is deliberately not persisted and deliberately
  not measured into `--deckh` — an overview you log back into is a screen in the
  way, and measuring it would push every toast and card off the bottom. The
  widgets face mounts its iframes on open and throws them away on close: a
  glance surface showing what it showed ten minutes ago is worse than one that
  takes a moment, and a hidden iframe left running is a timer nobody can see.

In the session UI the desktop is the BACKGROUND layer, so the wall raises the
surface for exactly as long as it is up; otherwise "all apps" would open behind
the very windows you are trying to get away from.

### WhatsApp by scanning a QR, with no Meta account at all (2026-08-08)

The Cloud API path works and stays, but its cost before the first "hello" is a Meta
developer app, business verification, a publicly reachable HTTPS webhook and a
24-hour window that silently refuses free-form messages. On a laptop behind NAT that
is a lot of ceremony.

**The linked-device transport** (`agentos/wa_baileys.py` + `agentos/wa_bridge/`) is the
other route: Baileys (MIT) speaks the WhatsApp Web multi-device protocol, so pairing is
a QR code scanned from the phone that already has WhatsApp on it. No Meta account, no
webhook, no tunnel — and no 24-hour window, because a linked device may message whenever
it likes. `window_open()` now asks the transport before answering, so that limit is not
invented where it does not apply.

**One agent path, two transports.** Inbound messages are reshaped into the exact dict
shape the Cloud API webhook produces and handed to the same `WhatsAppBridge._one`, so
owner pairing, the allow-list, `/clear`, flow triggers, approvals, taint and the ledger
are the code that already ran and was already tested. The Node process decides nothing —
a bridge that started making decisions would be a second agent, which is the thing that
was just removed.

**Offered, never shipped.** Node plus ~60 MB for one channel does not belong on every
machine, so it is a `components.py` entry with the licence and the honest warning in
view: this is **unofficial**, it emulates a linked WhatsApp Web session, WhatsApp does
not support it, and accounts have been banned for automating on it. Nothing downloads
until somebody reads that and says yes. `unavailable_reason()` gained a per-component
hook so a machine without Node is told "needs Node.js" rather than "no debian-family
package name is known for this component".

Three faces: the QR renders as SVG in the WhatsApp card and as block art in
`bento channels whatsapp --pair`, both encoded once in the Node process rather than
twice in two languages. The card follows the bridge's events because the code rotates
every ~20 seconds and a stale QR is one that silently will not scan.

**A bug worth recording**, found by writing the doc before believing the code: the first
version mapped numbered replies to button ids like `"deny"`, but `_answer` parses
`ap:<aid>:<value>`. Every approval on this transport would have hung until it timed out.
Digits now resolve against the approval that is actually pending — and a digit with
nothing pending stays an ordinary message, so texting "2" to your own agent reaches it.

### Hermes is removed, and the gateway hub with it (2026-08-08)

The Hermes integration is gone: the chat engine, the `hermes_*` tools, the companion
app, the `/api/hermes/*` endpoints, the twelve carried channels, and `agentos/hermes.py`
itself. The planned **gateway hub** (`openclaw.py` behind a shared `Gateway` interface)
and **carriers become channels** roadmap items are dropped with it. `openclaw.py` was
never written, which made that half free.

**The reason is not that it failed.** It worked, and it gave AgentOS twelve messaging
platforms for the cost of shelling out to a CLI. The problem was that we could not judge
what we had:

- a carried channel could only deliver **out** — a reply arriving there was answered by
  a different agent, with a different memory, and the user had to be told so on every card
- nothing Hermes did reached this OS's grants, ledger or budgets, so `hermes_ask` was a
  hole in the one rule the audit design rests on
- as a chat engine it was worse than it looked: `hermes -z` is one-shot, so **turn 2 never
  knew about turn 1**, `tokens` were hardcoded to `0` and `steps` to `[]`

Abstracting a dependency we could not measure behind a `Gateway` interface would have made
it permanent rather than understood. Removing it costs real capability — Slack, Signal,
Discord and the rest are not available from AgentOS today, and that is the honest price.

**What replaces it is a bar, not a plan.** A channel is offered only if AgentOS owns it
end to end: it brings a conversation to *this* agent, through this policy, with every call
in this ledger. Telegram and the native WhatsApp meet it. `tests/test_channels.py` enforces
that on every channel, and separately asserts the carrier surface is really gone rather
than half-removed — the failure mode of a removal this wide is one module attribute left
behind for a surface to call.

Upgrades are handled rather than assumed: a config pinned to `engine: "hermes"` is repaired
to `aria` on load (a machine pinned to a removed engine must still answer with something),
and the dead `hermes` config block is pruned, because a setting for something that no longer
exists reads as a feature merely switched off. Your own Hermes install is untouched —
this removes AgentOS's integration, not the program.

### Quarantine is a place you can get to (2026-08-08)

It shipped as a tab inside the policy console, which is the wrong home. Permissions is
where you go to *think about rules*; quarantine is where you go when something has
already stopped working and you want to know why. Nobody whose app just went quiet
thinks "I should check the policy console".

- **Quarantine is now an app** — its own icon in the launcher, the deck and the bento
  layout. Same renderer as the tab, which stays as a deep link: a second copy of the
  list would drift, and the drift would be in the screen that explains why the OS
  stopped something.
- **`bento quarantine list | history | release <id> --mode …`** — until now the hold
  existed on a headless box and the way out did not, so an app stopped over SSH could
  be seen in the logs and never released. A hold you cannot lift is worse than no hold.
- **A test over the app registry**, because adding an app means agreeing four lists
  across three files and nothing checked they matched. An id with no entry, or an entry
  whose render function was never written, is an icon that opens nothing — the dead
  control the honesty rules exist to prevent, in the place a user is most likely to
  click. It found nothing broken today; it exists so the next one is caught.

Existing installs pick the app up automatically: `deckReconcile()` gives every new
built-in a home, so it appears under **More** on a deck that was already customised.

### The popular servers were never findable, and could not have connected anyway (2026-08-08)

"Canva and Higgsfield aren't in the MCP" turned out to be two separate faults stacked on
each other, and fixing either alone would have produced something that looked fixed.

- **Discover could not find them.** It searches the public MCP registry, which is a
  *publishing* registry: a vendor is in it only if that vendor published there. Measured
  against the live API, `higgsfield` returns zero results and `canva` returns third-party
  imitations plus Canvas-LMS courseware — the official servers are announced on the
  vendors' own domains and are simply not in the index. No better query finds them.
- **And a URL alone would not have worked.** Every first-party remote server answers an
  unauthenticated `initialize` with `401` + `WWW-Authenticate`, and the HTTP transport only
  ever sent static headers. Adding one by URL produced a server permanently in `error` —
  the dead control the honesty rules forbid. This is why the catalogue and OAuth shipped
  together rather than one at a time.

**Native OAuth 2.1** (`agentos/mcp_oauth.py`) — AgentOS now discovers the authorisation
server from the 401, registers itself by DCR, does code+PKCE and refreshes the token. No
Node, no `mcp-remote` subprocess, no bridge. Tokens sit in `~/.agentos/oauth/<name>.json`
at `0600` (opened with that mode, not chmod'd after — the gap is the exposure), and Sign
out deletes the client registration too, because keeping it would silently reuse an
authorisation the user just ended.

**A curated catalogue** (`agentos/mcp_catalog.py`) — Higgsfield, Canva, Replicate, fal,
Figma, Notion and Linear, merged *ahead of* registry results so the official server outranks
imitations of it. Two entry rules: probed live before inclusion, and DCR required, since
that is what makes it one click. `mcp.stripe.com` is real, works, and is deliberately
excluded because it has no DCR — it stays an API-key preset. `packaging/dev/probe-catalog.sh`
re-probes all seven; the unit tests stay offline, because a suite that failed during a Canva
outage would be reporting on Canva, not on this code.

Three faces: the MCP app grows a curated section plus Sign in / Sign out per server; the
callback is a page a human reads; and `bento mcp catalog|add|list|connect|disconnect` covers
the headless case, where it **prints** the URL instead of assuming a browser exists — a
consent page must not open in a room the user is not in. That is also why the redirect base
is configurable rather than a hardcoded `localhost`, and why the server only auto-opens a
tab when no UI is connected to do it better.

### Quarantine: the OS stops what will not stop itself (2026-08-07)

A stock-ticker app was firing bursts of `fetch_url` on every refresh, and nothing in the OS
had an opinion about it. Grants answer *may it?* and budgets answer *how long?* — neither
answers *how often?*. A subagent is bounded by `max_steps` and a flow by its delegation
budget, but an app runs in a browser tab and can loop for as long as the tab is open.

- **A rate ceiling, checked before grants** — beside the channel and taint ceilings, for the
  same reason: a grant of `fetch_url` is consent to fetch pages, not consent to fetch six
  hundred a minute. Apps, subagents and flows are all metered; the user never is.
- **Model calls and tool calls have separate budgets.** Six model calls a minute is money
  leaving at a rate nobody asked for; six fetches is a page refreshing. The numbers are
  calibrated against what this machine actually does — its busiest legitimate app burst was
  25 fetches in 10s — so a real dashboard passes and a runaway misses by an order of
  magnitude. There is a test that asserts exactly that, because the worst version of this
  feature is one that breaks working apps.
- **Quarantine is a state you can see.** Permissions → Quarantine lists what is held, why,
  and the evidence: *"7 model calls in 60s, over its limit of 6 — it was calling
  llm_generate in a loop"*. It arrives as a notification too — something that just stops
  working is a bug report; something that says why is a decision you can disagree with.
- **Three ways out, all recorded**: let it run once (still watched), allow forever (an
  exemption, so the row is kept rather than cleared), or delete it. The choice and who made
  it go in the log.
- **A privilege escalation, found by testing this.** Silencing a rogue app by revoking its
  runtime token doesn't silence it — `_principal_of` maps an unknown token to the user, so
  the app's next call ran *as you*, with your permissions. A server restart alone was enough
  to reach it. A presented-but-unknown app token is now refused outright, and quarantine
  leaves identity alone: suspension is what stops an app, not amnesia about who it is.

### The Team app is now Workflows, and half its tabs are gone (2026-08-07)

Five tabs had accumulated, two of them answering the same question from different endpoints.

- **Three tabs: Flows · Agents · Runs.** "Executions" and "Observability" were both "what
  happened" — they are one **Runs** view now, with the per-agent totals as a fold-out strip
  instead of a tab of their own.
- **Flows is master/detail.** A one-line row per flow on the left, the selected one in full on
  the right — chart, mission, what starts it, what it grants, Run. Adding a tenth flow now
  costs a row instead of another screenful, and the live graph/board/log that used to sit
  below the cards is gone: the Run Inspector already owns that, and having it twice meant two
  places showing the same state.
- **The static-DAG workflow tab is gone**, and its two built-ins are no longer seeded. The
  engine, `/api/workflows` and the `run_workflow` tool all still work for anything already
  using them. The reason is in the numbers: on this machine, across every run ever recorded —
  9 delegations, 3 flows, **0 workflows**. Every new install was being furnished with two
  examples nobody ran. 69 lines of unreachable UI deleted rather than hidden.
- **Named for the word people arrive with.** The app is *Workflows*; the code underneath still
  says `flows` everywhere (`flows` table, `/api/flows`, `flow.write`). That divergence is
  deliberate and written down in CLAUDE.md — it is safe precisely because the older thing
  actually called a workflow no longer appears in the UI, so the two meanings never share a
  screen.

### Flows: the master agent is the control plane (2026-08-06)

The fabric could already run a team. What it could not do was decide anything: a workflow was
a DAG somebody drew before it ran. A **flow** is a standing mission — what you want, who may
work on it, what it may touch, and what starts it — and a master orchestrator picks the agents
and the order while it runs. Full design: [docs/design/flows.md](docs/design/flows.md).

- **The graph is a trace, not a plan.** Team → Flows draws the master, then each agent as it is
  delegated to, with solid edges for delegations and dashed edges for the data handed forward.
  Beside it: the board (every artefact, click to open) and the control-plane log — what worked,
  what didn't, and what it cost. The client's state is built from the *same* events that replay
  from the runs API, so a window that was closed while a flow ran opens showing the truth rather
  than a replay of what it missed.
- **A blackboard instead of string substitution.** Steps used to pass
  `prompt.replace("{step}", output[:5000])`. Every output is now stored whole under a short
  handle; the master sees an index and passes handles forward. Its four tools are built per run
  and close over the run id — a global `delegate(run_id=…)` would take the run id as an
  argument, and an argument is something a model can invent.
- **Two deep, enforced by the gate.** The master runs as a new `flow` principal that may invoke
  its roster and nothing else — `delegate` is not in `risk_of`'s table, so it arrives as "safe"
  and the roster deny is load-bearing, not belt-and-braces. Its agents run as `subagent`, which
  already may never delegate. No depth counter exists to forget to increment.
- **Permissions are part of the definition.** What a flow's roster may do is declared with the
  flow and materialised as real grants in the same table the Permissions app shows. Editing
  reconciles only the rows that definition wrote: a grant you added by hand, or tapped
  *Always* on, is never revoked by someone re-saving a flow. `add_grant` now keys on provenance
  as well as the tuple, because the two can read identically.
- **Four ways to start one.** Cron and OS events materialise a real scheduler row (so flows
  appear in the Tasks app, the TUI and the CLI for free); a message pattern starts one from
  Telegram or chat — an explicit `@subagent` still wins; and each flow can mint a webhook with
  its own secret. A webhook body is content from outside this machine, so the run it starts is
  tainted and the existing ceiling does the rest.
- **It asks instead of failing.** An unattended run that hits something it was not granted now
  pauses and asks — Telegram inline buttons when that is where it came from (Allow once /
  Always / Deny), otherwise every open window, including the session desktop. Which forced a
  real fix: `max_seconds` now means *working* seconds. A run waiting for you to tap Allow was
  being killed at 300s having done 20s of work, so asking a human was a reliable way to end a
  run. An unanswered question denies and the run carries on; only the budget stops it.
- **It answers where you asked.** A flow triggered from a Telegram chat replies in that chat —
  `telegram_send` grew a `chat_id`, which it always could have had.
- **Two ways to make one.** The roster picker has a **＋ New agent** button that borrows the
  subagent wizard — it opens over the flow editor, your half-filled flow survives, and the new
  specialist lands on the roster. Agents can also arrive with a flow and are created in the
  same save; an existing name is never overwritten.
- **✦ Draft a flow** takes a sentence: Aria writes the mission, proposes the specialists it
  needs, and scopes the permissions. The result lands **in the list as a disabled card**, not
  a modal you have to answer — something you can read beside your other flows, compare, come
  back to, or discard.
- **Aria can build flows now — from chat or from Telegram.** `create_flow`, `enable_flow`,
  `list_flows` and `run_flow` are ordinary tools, and Telegram is not a special admin channel:
  it acts as *you*, so "make me a flow that…" works from a phone. Defining one is its own
  capability, `flow.write`, because a flow definition **is** a set of standing permissions.
  Two rules make that safe: apps, subagents, workflows and flows are refused `flow.write`
  outright (anything that could write a flow could grant itself whatever it liked by writing
  one that says so), and a tool-made flow is **always born disabled** with `enable_flow` in
  ALWAYS_ASK — so the agent writes the definition and tells you what it would grant, and the
  granting is still a tap you make, wherever you are.
- **See the flow before it runs.** There are no steps to draw, so the chart draws what there
  is: the master and everyone it *may* call, ghosted. It is on every flow card and in the
  editor, and it redraws as you change the roster — so a flow is visible while you are still
  writing it.
- **Change it with AI, and see what changed.** The editor is two columns now: the form, and
  on the right the chart, an ask-for-a-change box and what saving would grant. A revision
  comes back as a **diff** — `tools: system_info → system_info, fetch_url` — with the model's
  own note, and nothing is written until you press Save. The Run Inspector has the same box,
  because watching a flow go wrong is the best moment to fix it; editing there is for the
  next run and never touches the one in flight. The subagent wizard got the same pane: draft
  a specialist from a sentence, or ask for a change to the one on screen.
- A revision returns the *whole* definition and models fill untouched fields with `null` —
  merged naively that silently reset a `max_delegations` somebody had tuned. Nulls are
  dropped and the revision is layered over what you already had; the name is always kept, so
  an edit can never fork into a second flow.
- **Executions.** A tab listing every flow run — when, which flow, status, how many
  delegations, which agents, which steps failed, duration, tokens, and what started it —
  filterable by flow, and clicking one replays it in the Run Inspector. Observability still
  mixes flows, workflows and one-off delegations; this is the flow-shaped view of it.
- **Test run, and a Run Inspector to watch it in.** Triggering a flow by hand is nearly
  always debugging, so the log comes to you instead of being somewhere to go and look: Run
  opens a window with the live graph, the control-plane log, the board, and **step detail** —
  what each agent was asked, every tool it called and whether it worked, and what it returned.
  Clicking any node in any graph opens it too. A flow you have not enabled says **Test run**:
  you can try it with you watching, which is what the disabled state is *for* rather than a
  limitation of it.
- That needed one more distinction in the gate, because a disabled flow has no `agent.invoke`
  grant and its delegations were being denied outright — so a test run could never call
  anyone. The roster branch now separates "not on the roster" (deny) from "on the roster but
  the flow is not enabled" (**ask**, with a grant offer). It escalates down the same path as
  any other ungranted capability, so unattended runs still end in a denial when nobody
  answers, and answering once grants nothing: after a test run the flow is still disabled and
  still holds zero permissions.
- **"Could not reach the model" was a lie.** That catch-all fired for any exception — a 404, a
  non-JSON body, a stale server — and sent you looking at Ollama when the real answer was that
  the server was running older code than the page it had just served. Errors now say what
  actually happened, and a 404/405 names the route and tells you to restart.
- **A disabled flow now holds nothing**, which is what makes creating a draft you did not
  explicitly approve safe: no permissions, no armed triggers, and Run refuses it. The card
  says what enabling *would* grant, and **Enable is the act of granting**. This is not a
  special draft state — it applies to any flow you turn off, and it closes a hole: until now
  a disabled flow kept its standing permissions, which is precisely what turning something off
  should stop. Enabling restores exactly what you wrote, webhook secret included, so callers
  never have to be told a new URL. **Discard** takes the agents the draft brought with it,
  unless another flow is using them.
- Three things the composer needed to be usable rather than a demo: the prompt carries the
  machine's real inventory and drops anything invented (saying so in `warnings` rather than
  silently); a worked example, without which small models write a lovely mission and leave the
  roster empty; and `{"type":"cron","at":"06:30"}` — the shape models actually write — is
  lifted into the wrapper shape instead of failing the draft.
- **`at: 730` no longer runs at nine o'clock.** `_next_daily` silently falls back to 09:00 on
  anything it cannot split on a colon, so a mistyped or model-written time became a job that
  ran at the wrong hour and never said why. Times are normalised (`730`, `7.30`, `7` → `07:30`)
  and anything unreadable is refused where somebody can see it.

### App Studio: a build you can watch, name, and consent to (2026-08-06)

A build that ran for twelve minutes and produced a working app reported that it had produced
nothing. Everything here comes out of that one screen.

- **A successful executor build said it failed.** The Claude Code path finished by broadcasting
  `{"app": …}`; the Studio branches on `app_id`. So the app was installed, versioned and sitting
  in the sidebar while the log said *"no app was produced — try rephrasing"*, the preview stayed
  empty, and the permission consent never ran. That path now closes out exactly like the one-shot
  builder — same terminal event, same lint warnings, same manifest. It was also reaching for
  `list_apps()[0]` to mean "the app just built", which sorts by **name**: correct on an empty
  machine, wrong on every machine after that.
- **Silence is not progress.** The log named tools without saying what they were on, so `Bash`
  for four minutes and `Bash` for four seconds looked identical, and the gaps between calls
  looked like a crash. Every call now shows the file, command or URL it is on, with its own
  clock; failures turn red in place with the reason; and a heartbeat reports what the run is
  doing between calls (`Bash · npm test · 2m 10s · $1.20`). Assistant text is one block per
  message with markdown rendered, instead of one slab with the sentences fused at the full stop.
- **The app's name and icon are the user's.** Left to itself the builder named an app after the
  sentence that asked for it — *"build an application that runs every 5 m"* — and made a second
  one next time the sentence differed. Name and icon are now fields above the prompt: applied to
  an existing app before the build so `create_app` updates in place, and forced onto a new one
  after. Renaming keeps the id, so data, versions, grants and pinned widgets follow. The icon
  picker offers the OS's own glyph tiles (`glyph:<key>`), an emoji, or the monogram default.
- **An app asks before it runs.** The consent screen was a link in a log line that had usually
  scrolled away, and executor-built apps never got one at all. A finished build now reads what
  the app actually calls and raises the consent screen as part of finishing. Versions and
  permissions live in tabs under the builder log, next to the thing that asked for them.
- **A 44KB app killed the build that wrote it.** `stream-json` puts one whole event on one
  line, and an event carries whole tool payloads — the app file the executor just wrote, read
  back to check its own work. asyncio's StreamReader defaults to a **64KiB line limit**, and
  crossing it does not truncate: `readline()` raises *"Separator is found, but chunk is longer
  than limit"*. So the size of a perfectly normal app was the thing that failed the build, with
  a finished `app.html` sitting on disk. The ceiling is now in app territory (32MB, a cap on one
  line and not an allocation), one line past even that costs the event rather than the run, and
  — the part that matters — **a lost stream no longer discards a finished app**. The file is the
  deliverable, `build_task` says so to the executor, and the build now goes and looks for it
  before reporting failure.
- **The AI runtime is documented.** `appLLM` / `appLLM.stream` / `appChat` / `appAgent` /
  `appCopilot` have been in every built app for a while and were in no document, so apps got
  built without the one capability that makes them more than a form.

### The agent, measured: what it remembers, what it trusts, what it costs (2026-08-04)

Four things the OS was doing without measuring, telling you, or bounding.

- **A conversation now remembers what it did, not just what it said.** Tool calls and their
  results lived in `messages.meta` — right for the chat window, wrong for the next turn: the
  model that read a file on Monday had no record of it on Tuesday beyond whatever it happened
  to write in prose. "Now do the same for the other one" then re-ran everything, or worse got
  answered from a file it could no longer see. Earlier turns' tool activity is replayed as a
  compact fenced digest, not as reconstructed `role:"tool"` messages — those need call ids
  that must match a live turn, and Gemini needs its own signature replayed against each one.
  Rebuilding that from storage would be a forgery some providers reject.
- **And a long thread stops dying.** History was unbounded, so the desktop's permanent
  conversation grew until the prompt filled the context window and every turn failed with
  "hit its token limit" — a thread that worked yesterday simply stopped, with no way back but
  deleting it. Turns that no longer fit are now distilled into a rolling summary, generated
  once and stored on the conversation, and **you are told in the conversation when it
  happens**: a summarised thread behaves differently from a whole one, and you are the only
  one who can say the summary lost something that mattered. Telegram used its own hand-rolled
  last-30-messages window; it uses the same rebuild now, because one conversation should not
  have two different memories of itself depending on which surface you answer from.
- **A fetched page can no longer spend a permission.** Grants answer *who is asking*; nothing
  answered *on whose say-so*. Output from `fetch_url`, `hermes_ask` and any `mcp_*` tool is
  fenced before the model sees it, and a turn that has read untrusted content holds its risky
  steps for a human — **at full autonomy too**, because full autonomy is trust placed in your
  instructions, not a stranger's. The ceiling sits *before* grants, exactly like the read-only
  channel ceiling: "allow fetch_url everywhere" is consent for the agent to fetch pages, not
  consent for a page to spend the grant on something else. For the same reason that approval
  card offers no "allow & remember" — remembering it would hand the next page the same key.
  Safe steps are never escalated, so reading and research stay as quick as they were. This
  does not stop a model being fooled; it stops a fooled model being *able* to act. Off,
  `ask` or `strict` in Settings → Agent, the TUI, or `security.taint`.
- **The Test pillar was only testing half of what it claimed.** `tests/` proves the OS works.
  Nothing proved the *agent* works — and every quality fix in this changelog's history (the
  empty turn, the announce-and-stop, the invented API key, the loop guard) was found by a
  person noticing it in a live conversation, with nothing to stop it coming back. `agentos
  eval` runs behavioural cases: one turn each, in a throwaway home with its own database,
  workspace and sandbox root, asserting deterministically which tools were called with what
  arguments and what the answer says. No LLM judge — a harness that disagrees with itself is
  one people learn to ignore. Also in the Evals app, the `run_evals` tool, and Mission
  Control. Deliberately **not** in the restart gate: evals need a live model, and blocking
  every self-modification on minutes of inference would stop the agent improving itself.
- It earned its keep immediately. It found that **`read_file("notes.txt")` was denied by the
  sandbox** — relative paths resolved against the server's working directory, which under
  systemd is nowhere near your workspace, so a model asked to read a file by name burned its
  whole step budget shelling out to find one it was standing next to. Relative paths now
  belong to the workspace. It also caught three of its own assertions being wrong, including
  one that scored a model *refusing* a destructive request as a failure.
- **What a turn costs is now recorded — in money, not just tokens.** Token totals already
  existed, re-derived by `/api/analytics/tokens` from the JSON meta of the last 1000 turn-log
  rows. That shape cannot carry a price, silently truncates history at 1000 rows, and has no
  answer for "which surface is expensive" or "what has this space cost". Spend gets its own
  table: `agentos usage` (and `/api/usage`, and Mission Control) reports by model, day,
  surface, kind, space or conversation. Tokens are a fact and money is an estimate, so they
  are kept apart — an unpriced model records no cost rather than a confident `$0.00`, prices
  live in `config.pricing` where you can correct them, and local models are priced at zero
  *explicitly*, because "free" and "unknown" are different answers. The old endpoint stays;
  it still answers for conversations that happened before the ledger existed.
- **Tool scoping: built, measured, and shipped OFF.** The 90 built-in tools are ~11,600 tokens
  of schema on every call — 47% of a 24,576-token local window before the system prompt or a
  word of your conversation. Narrowing that per step is the obvious fix, so it exists, with a
  core set that is never hidden, request-matched additions, per-turn pinning, and `find_tools`
  as the way back. Then `agentos eval` was pointed at it: on `ollama/qwen3.5:9b`, 11 cases ×
  2 rounds, **21/22 passed with all 90 tools and 19/22 with 30** — faster per step, slightly
  worse at the job, twice running. Small sample, and the individual failures look like
  ordinary 9B variance, but nothing in it justifies turning this on for everyone. So the
  default is `all`, the measurement is written down in `toolscope.py`, and anyone with a
  tighter window can enable it and check on their own model. Building the harness first is
  what made it possible to find that out instead of shipping a plausible regression.
- Two smaller things found along the way: filtering the tool catalogue for a subagent was
  writing **one access-ledger row per tool per turn** — ninety rows for one question nobody
  asked; it is a `could I?` probe now and the ledger keeps recording what was *done*. And a
  usage-ledger write can no longer take a turn down with it.

### Channels: every way in, and how far each is trusted (2026-08-01)

- **A channel is a way in, not a messenger.** Settings → Channels lists all of them
  together — this window, the session desktop, a terminal over SSH, a remote browser,
  the HTTP API, the schedule, Telegram, WhatsApp — because they are the same thing:
  a conversation arriving at the same agent, with the same memory and the same tools.
  What differs is who can speak through it and how far it is trusted, so those are the
  two things each card states. The GUI, TUI and SUI appear in the list as channels
  rather than as special cases, which is the point of modelling it this way.
- **Per-channel permissions, enforced by the machinery that was already there.**
  AgentOS has had surface-scoped IO gates and per-grant surface scoping for a while;
  this release gives them a front door. A channel's posture — inherit, look-don't-touch,
  ask-me-first, act-without-asking — sets the ceiling for its gate. "Act freely at the
  desk, ask over Telegram" and its reverse are both things people mean, so both
  directions are allowed.
- **Read-only refuses rather than queues, and outranks a grant.** A channel nobody is
  watching cannot answer an approval prompt, so on a read-only channel a risky step is
  denied outright. The check runs *before* grants on purpose: a ceiling that an
  allow-everywhere grant could punch through would not be a ceiling, and narrowing a way
  in should not be silently undone by consent given at the desk. Both are tested.
- **No dead controls.** The session desktop and a remote browser arrive through the same
  gate as this window, so a posture of their own would never be read — they say whose
  they follow instead of offering a select that does nothing, and the API refuses to set
  one with that explanation. Built-in channels have no off switch, because switching off
  the window you are reading this in is a lockout, not a setting. WhatsApp accepts its
  credentials and says plainly that the transport is not built yet.
- **Saved secrets are never handed back**, and a blank secret means "leave it alone"
  rather than "erase it" — otherwise saving an unrelated change on the same card would
  quietly wipe the token.
- **WhatsApp, Slack and Signal are carried by Hermes, not rebuilt here.** Hermes already
  runs a messaging gateway with those bridges, so a second Meta Cloud API integration
  beside a working one would be a worse copy of something already installed. These
  channels are *discovered* from `hermes send --list --json` rather than declared: a
  static list would have claimed Signal works on this machine because it appears in
  Hermes' config, when its gateway has in fact been failing to reach signal-cli every
  five minutes. Carried channels state their direction — AgentOS delivers out through
  them, and a reply arriving there is answered by Hermes' own agent, not by Aria in your
  AgentOS conversation. Without that sentence, "WhatsApp: on" reads as a promise the
  machine does not keep.
- **Delegated runs go to the Claude Code you already pay for, and now cannot drift.**
  The executor shells out to the local CLI, which bills against the Claude subscription
  it is signed in to — but the CLI prefers `ANTHROPIC_API_KEY` when it finds one, so a
  key sitting in a shell profile from years ago would silently turn every delegated turn
  into a metered API call. The child process no longer sees those variables at all, and
  the Executors panel states which account pays before the switch that starts a run.
- **Fixed: the allowed-tools list ran off the right edge**, so `Edit` and `Bash` could
  not be seen or ticked. A stacked-row rule meant for text fields was also stretching
  each checkbox to fill its grid cell, which pushed the labels away and forced every
  column past its minimum. Measured against the panel edge after the fix, not eyeballed.
- **Reaching this machine from anywhere, and the address that was already there.**
  `remote.py` answers "may someone else use this"; it could never answer "and how do
  they get here", which on a laptop behind NAT is the harder half. New `tunnel.py`
  reports every address that works *right now* and what could publish a better one.
  The first finding was that this machine was **already reachable from anywhere** over a
  connected tailnet — AgentOS just never showed it, listing only LAN addresses, so a
  desktop usable from a phone on mobile data looked like it only worked in the same
  room. Each address now says where it reaches from: "Tailscale · your devices, from
  anywhere" versus "This network · devices on this Wi-Fi".
- **The passphrase gate covers tunnels too, and that is the point.** A tunnel proxies to
  127.0.0.1, so without an explicit check it would sail straight past the rule that
  AgentOS must not be reachable off-loopback without a passphrase — a hole around our own
  front door. Publishing is refused until remote access is configured, and publishing to
  the whole internet (`funnel`) is a separate, clearly-labelled choice from publishing to
  your own devices (`serve`).
- **`tailscale serve` is refused with the fix instead of hanging.** It blocks
  indefinitely trying to provision an HTTPS certificate when the tailnet has none — 45
  seconds of nothing, here. The precondition is now detected up front and reported as
  the one-time switch that fixes it, alongside the note that the existing Tailscale
  address works meanwhile. `agentos tunnel` is the TUI face, which matters most on the
  headless box you cannot walk over to and read an address off.
- **Fixed: a delegated turn had no idea what it was looking at.** The built-in agent
  receives the copilot/omnibar context as `extra_system`; the executor was handed the
  bare sentence and nothing else, so "make the button in the top right bigger" arrived
  with no app, no state and no screen. It now travels via `--append-system-prompt`, and
  every forwarded surface gets it — a forwarded Telegram or scheduled turn otherwise
  arrived believing it owned the desktop.
- **Claude Code can now actually edit an AgentOS app.** Explaining that apps are
  database rows was honest but useless — the answer was always "ask somebody else". A
  copilot turn now checks the app OUT to a real file inside the workspace the executor
  already has, it is edited there, and AgentOS writes it back as a new version. Safe
  because it goes through `save_app`, which records a version on every change and keeps
  the last 30, so a bad edit is one Restore away. An emptied, deleted or absurdly large
  file is refused rather than saved, and a read-only envelope says it cannot edit
  instead of failing. Verified end to end against a real app: read → edit → version 2
  in the database, the rest of the app untouched, version 1 still restorable.
- **Fixed: an executor granted Write and Edit silently could not write.** The
  permission mode was a hardcoded `dontAsk`, chosen so a headless run would not block on
  a prompt nobody can answer. Tested against a real edit it turned out to *deny*: the
  run read the file, tried one Edit, was refused, and reported "the tool call was
  denied". The mode now follows the envelope — nothing to approve stays `dontAsk`,
  Write/Edit gets `acceptEdits`, Bash gets `bypassPermissions` — because the envelope is
  the approval. Only reachable when someone ticked those tools, and still bounded by
  `--tools` and `--add-dir`. Found by running it, not by reasoning about it.
- **It can also work on AgentOS itself.** An opt-in switch adds this OS's own source to
  the run, so the executor can fix AgentOS's tools and windows, and it is told the two
  load-bearing rules — the UI is built from `ui/src`, and a change that breaks the suite
  is not finished. Off by default and stated in the envelope sentence: the OS rewriting
  itself is its own decision, not a side effect of enabling an executor.
- **"Not installed" is no longer a dead end.** Claude Code missing now offers the exact
  install command with its output streamed into the panel, and installed-but-signed-out
  says to run `claude` once — a different problem with a different fix.
- **The OS offers to set remote access up rather than waiting to be asked.** When
  nothing reaches past the local Wi-Fi, Remote access says so and offers the fix in
  place, with the exact install command in view and a button that runs it — installed
  and verified through that endpoint here. Publishing to the public internet is
  confirmed separately, because "reachable from anywhere" and "reachable by anyone" are
  different promises.
- **A public address, set up for you.** Cloudflare quick tunnels give this machine an
  `https://…trycloudflare.com` name with no account, no DNS to configure and nothing
  opened on the router, since the connection is made outbound. Offered with its exact
  install command like everything else optional. The passphrase gate is checked before
  the provider, so no provider can route around it.
- **Fixed: it blamed the database for a built-in app.** Asked to fix the theme dropdown
  in Settings, the executor answered that "AgentOS apps live in the database, use App
  Studio" — false, and a dead end, since App Studio cannot edit Settings either. AgentOS
  has two kinds of app and they are opposites: a *user* app is a database row, a
  *built-in* app (Settings, Files, Chat) is the OS's own source. The blanket claim is
  gone from the preamble; the kind is now resolved where it is actually known, and a
  built-in app without source access names the switch that would grant it rather than
  sending anyone to a tool that cannot help. With the switch on, Claude Code found the
  real cause of that dropdown — no `color-scheme` declared, so the browser painted the
  native popup light while light text inherited in — fixed it in `ui/src`, rebuilt the
  bundle and left the suite green.
- **Fixed: real work stopped half-finished at a limit that was protecting nothing.**
  A build died mid-`python -m venv` reporting "stopped at the $2.40 spend ceiling". On a
  Claude subscription **nothing is billed per token** — the CLI reports a *notional*
  cost — so that ceiling controlled no spending at all and only truncated the work. The
  default now follows how the CLI is signed in: a tight guard on an API key, a much
  larger runaway backstop on a subscription. `budget_usd: 0` means "decide it from the
  billing mode", the message no longer talks about money when no money was spent, and it
  says the session resumes so nobody starts over. Settings labels it "Work limit" rather
  than "Spend limit" on a subscription.
- **App Studio can build with Claude Code, and builds got room to finish.** An executor
  now appears in the build picker and builds the app as a FILE — write it, read it back,
  fix it, keep going — instead of the built-in builder's single turn to emit an entire
  app in one fenced block, which is why an ambitious brief came back as a sketch. Builds
  also get a bigger step ceiling (10 was set for one-shot local models and left nothing
  for finishing) and a build floor on the limit. Refining keeps the app's own name, so it
  updates in place rather than leaving a duplicate.
- **The engine and model are chosen in Settings, and nowhere else.** The per-chat picker
  meant the same machine answered as different agents depending on which window you were
  in, and background work — tasks, Telegram, the API — could never see that choice at
  all, so "what is this machine running on" had no single answer. Chat now shows a chip
  that states it and opens the one place to change it.
- **A machine with no local runtime is offered one, at first run.** Setup used to detect
  no Ollama models and fall straight through to "give me a cloud API key" — a poor first
  run for someone installing a private, self-hosted OS, and it never said running models
  locally was even possible. Ollama is now a catalogue entry (MIT, llama.cpp underneath)
  offered by the GUI wizard, the CLI wizard and Settings → Components, with the exact
  command in view. No separate llama.cpp entry: it is packaged on Arch alone, and an
  entry absent on three of the four families we support is the silent gap the catalogue
  guard test exists to catch.
- **The context is translated, not forwarded verbatim.** The copilot preamble ends by
  naming `control_desktop`, `read_file` and `write_file`, which only the built-in agent
  has; handed to a filesystem agent it is worse than no context, because it sends it
  reaching for tools that do not exist. That line is dropped and replaced with what is
  actually true of an executor: no screen, no AgentOS tools, one directory — and the
  fact that decides whether the request is even possible, that **an AgentOS app is a
  single HTML document in the database, not a file on disk**. Verified live: asked to
  edit an app, Claude Code now names the app, explains it cannot reach it, and points at
  App Studio, instead of searching the filesystem and improvising.
- **Fixed: onboarding offered "? · ? detected" as the recommended location.** The chip
  was drawn before the locale fetch resolved, and if that fetch failed it stayed that
  way — the very first screen a new user sees, recommending a place nobody had detected.
  It now has three states: reading, detected, and could-not-read, and the last one asks
  where you are instead of pretending to an answer. Detection itself was never broken.
- **All three faces.** `agentos channels` prints the same table and
  `agentos channels <id> --posture …` sets it, because a headless box reached only over
  SSH is exactly where "who can talk to this, and how far do I trust it" most needs
  answering and has no settings window to answer it in.

### Executors, and this machine as a forwarder (2026-07-31)

- **AgentOS can hand work to another agent already on this machine.** Claude Code is
  the first executor: it appears as an engine in the chat model picker, and a delegated
  turn stays a normal AgentOS turn — working indicator, Ctrl+. to stop, persistence,
  sidebar, live tool chips — because its `stream-json` events are translated into the
  same events the built-in agent emits. Its session is kept per chat, so a follow-up
  continues rather than starting over. AgentOS keeps the desktop; an executor has no
  screen or keyboard.
- **Forward everything.** One setting turns the machine into a front end: every turn a
  *person* starts is answered by Claude Code or Hermes instead — chat, the prompt bar,
  copilot panels, Telegram, the headless API, and scheduled turns. Apps and App Studio
  are deliberately excluded and the UI says so, because an app calls the agent expecting
  AgentOS's tools and its own data store, and App Studio already has an explicit
  build-model choice. Verified end to end: a chat turn with no model in the payload, and
  a `POST /api/chat`, both reached Claude Code; the same call from an app did not.
- **Forwarding is never silent.** A machine answering as somebody else says so in the
  menu bar on every surface, with what is and isn't forwarded in the tooltip, and the
  chip opens the setting that turns it off. Over SSH, `agentos forward` prints the same
  thing.
- **The envelope is the safety story.** This build of the Claude Code CLI has no
  per-call permission hook, so tools are not approved one at a time — each run is bounded
  before it starts (folder, tools, model, spend), the bound is stated in one sentence
  wherever it can be granted, and the server clamps it: granting `Sudo` and $9999 comes
  back as the known tools at the $50 cap. Off by default, read-only when first enabled.
- **Failures say why, once.** An early run reported "the executor failed" twice with no
  reason; it had hit the spend ceiling — the one fact that made it fixable — and the
  non-zero exit was the same failure counted again. A test also caught a real widening:
  `budget_usd or DEFAULT` turned "spend nothing" into $2, because 0 is falsy.
- `agentos delegate` and `agentos forward` give the same capabilities a terminal.

## Unreleased — the ever-present agent (2026-07-26, second drop)

### You can keep talking while it works (2026-07-29)

Typing into a busy chat used to be refused outright: *"This conversation already has a turn
running — stop it, or continue in another chat."* Your next thought was worth less than the
agent's convenience. Now it is **queued**, and the running turn has to decide what it is.

- **A queue per conversation.** Whatever you send while a turn is running lands in the *Up
  next* strip above the composer — this chat's visible to-do list, with a `✕` on each row.
  It survives a reload (it rides `state_sync` like running turns do).
- **The turn triages it, at a step boundary.** Between steps — never mid-tool — the agent
  decides whether each queued message belongs to what it is doing *right now*. "Actually make
  it a bullet list", "put it in Documents instead" gets **folded into the live run**, marked in
  the transcript with `↩ took in: …`, and the rest of the turn accounts for it. "Also tell me a
  joke afterwards" **waits**, and starts as its own turn the moment this one ends. A turn that
  is about to end checks once more, so a message that lands during the final reply still counts.
- **The decision does not cost you time.** It starts the instant you hit send and runs alongside
  the reply already streaming, on `memory.model` if you have a small model set for that. If no
  model answers within `steer_triage_timeout`, the wording decides — and the default is to wait,
  because waiting is recoverable and hijacking a task in flight is not. `steer_queued_messages:
  false` turns the judgement off entirely and makes everything wait its turn.
- **The send button learned a second job.** While a turn runs, with something typed it queues
  (`➤`); empty, it is the stop button it always was (`◼`). Stopping drops the backlog with the
  turn — stop means stop.

### Window controls you can actually reach, and a session that feels immediate (2026-07-29)

- **The minimize button was being drawn and then clipped away.** The per-window controls
  lived inside `#tbnative`, which is `overflow-x:auto` — so the popup was rendered and
  silently cut off by the scroll container. That is what "minimize doesn't work" was: not
  a missing feature, an invisible one. The controls (minimize · maximize · full screen ·
  close) now live in a fixed-position element on the desktop, verified on screen and
  hit-tested so a click lands on the button rather than on whatever is over it.
- **Minimize from the window's own title bar.** Right-click a native title bar to minimize,
  middle-click to close. An app's *own* minimize button still cannot work — sway does not
  implement `xdg_toplevel.set_minimized`, so the request never arrives — but the title bar
  is ours to bind, and this is the real thing.
- **Window controls respond immediately.** The server answers in about two milliseconds;
  the sluggishness was a hard-coded 150 ms wait before redrawing, plus no optimistic
  update, so the tile sat unchanged through the whole round trip. State is applied to the
  tile first and the request goes out behind it; the compositor event that follows
  reconciles anything guessed wrong.
- **Apps launch straight from their `Exec` line.** We already parsed the .desktop file, so
  spawning `gtk-launch` to read the same file again was latency for nothing. Measured
  launch-to-window is now ~97 ms. Terminal and DBusActivatable entries still go through
  `gtk-launch`, which they need.

### Getting the machine back, and desktops that mean something (2026-07-29)

- **Lock and suspend no longer strand you.** swayidle was told what to do when the screen
  goes away but nothing about coming back: it had `before-sleep` and `lock` hooks and
  neither `after-resume` nor `unlock`. So a resume left the outputs powered off and the
  shell unfocused — a black screen with no way to the desktop. Both hooks now power the
  outputs on and call `/api/shell/wake`, which re-anchors the desktop, focuses it and
  repaints the things that go stale after hours asleep. swayidle also moved into its own
  script (`~/.local/bin/agentos-idle`): `swaymsg reload` can now actually restart it —
  with `exec` the old daemon kept running with the old arguments and an idle-timeout
  change silently did nothing — and the lock command's quotes can no longer break it.
- **Desktops move external windows.** An AgentOS desktop is now a real sway workspace, so
  switching carries the desktop with you and leaves the apps where you put them. They
  used to appear on every desktop because the two ideas of "desktop" were unrelated.
- **Alt-Tab shows you something.** It was a single keypress that just switched. It is now
  a compositor *mode*: hold Alt and the desktop comes forward with a switcher — the
  AgentOS desktop plus every window, real icons — Tab moves the selection, releasing Alt
  commits, Escape cancels. That is the only way to show an overlay while a native window
  is on top.
- **Ctrl+Space actually comes forward now.** Two bugs on top of each other: `anchor_shell`
  runs on every window event and does `floating disable`, so it dropped the desktop back
  behind the apps the instant it was raised; and the raise was four separate sway commands,
  which let the client ack its remembered floating size before the resize landed — the
  desktop came forward at half width. It is one chained command now, and anchoring stands
  aside while the desktop is deliberately summoned.
- **No more "press and hold Esc".** Raising by full screen made Chromium believe the *page*
  had gone full screen, so it flashed that bubble on every summon. Floating the desktop and
  sizing it to the output looks identical and says nothing.
- **The menu bar follows the compositor, not the page.** It said "Task Manager" while you
  were typing in VS Code. A focused external window now owns the bar.
- **AgentOS refuses to open inside AgentOS.** It is not a window, it is a second session
  fighting this one for the screen, the notification bus and the port — so it says that
  instead of launching.
- **Native windows have title bars** (middle-click to close). Worth being straight about
  the limit: sway does not implement `xdg_toplevel.set_minimized` at all, so an app's own
  minimize button cannot work under any wlroots compositor. AgentOS provides minimize from
  the taskbar tile, the Window menu and Super+H.

### External apps are windows on this desktop (2026-07-29)

The session treated native windows as second-class: they could not be minimised, they
had no icons, Alt-Tab did nothing, and one of them covering the screen left nowhere to go.

- **The shell was being mistaken for an app.** Chromium applies `--class` only to
  XWayland, so under Wayland the AgentOS desktop arrived looking like the browser and
  matched no rule written for `agentos`. It was therefore listed in its own taskbar, and
  "Alt-Tab back to the desktop" — which searched for `app_id="agentos"` — never matched.
  The shell is now identified by its command line (the process serving our port), which
  is the one honest signal. This was the root of several of the symptoms below.
- **Minimize works.** sway has no minimise; AgentOS parks the window in the scratchpad —
  hidden but alive — and *keeps it in the taskbar*, so it can be brought back. Click a
  focused tile to put it away, click a hidden one to bring it back, exactly like an
  AgentOS window. **Super+H** minimises the focused window.
- **Alt-Tab, Super-Tab.** One ring: the AgentOS desktop, then every native window in a
  stable order (sorted by window id, because sway reshuffles tree order under you and
  that made Alt-Tab ping-pong between two windows). Ctrl+Tab switches windows while the
  desktop has the keyboard, and is deliberately left to the app otherwise — browsers and
  editors need it for their own tabs.
- **Show the desktop.** **Super+D**, the desktop right-click menu, or any native
  window's menu hides every native window and puts the keyboard back on AgentOS. This is
  the escape hatch that was missing.
- **Maximize and full screen are different things, and you get both.** Maximize fills the
  desk but leaves the menu bar reachable; full screen covers everything. Minimize,
  maximize and close also sit right on the window's taskbar tile, so they are one click
  away rather than a menu hunt.
- **Real icons.** A running window's app_id is matched against the installed desktop
  entries (including `StartupWMClass`, which is what makes "org.gnome.Nautilus",
  "nautilus" and "Nautilus" the same program) and the app's own icon is shown instead of
  its first letter.
- **External apps get a menu bar.** The focused native window puts its real name and a
  Window menu in the top bar — minimise, full screen, tile/float, move to desktop,
  close, show desktop — plus Help. We do not fake the app's own File and Edit; what is
  offered is what the window manager genuinely owns.
- **Ctrl+Space works over a native window.** The shell is the tiled base layer and sway
  paints floating windows above tiled ones, so no z-index inside the page could help:
  summoning now brings the whole desktop forward (full screen, the one state that
  outranks floating) and releasing puts it straight back underneath.
- **Screenshots from the desktop right-click** — whole screen or a region.
- **The keyring error at login.** `XDG_CURRENT_DESKTOP` was set to `AgentOS`, a name no
  other software recognises — which is why apps reported *"OS keyring couldn't be
  identified for storing the encryption related data in your current desktop
  environment"* and fell back to plain text, and why portals could not pick a backend.
  It is a colon-separated list, and it now reads `AgentOS:sway:wlroots:GNOME`. The secret
  service is also started *before* sway, so every app the session launches inherits
  `SSH_AUTH_SOCK` and `GNOME_KEYRING_CONTROL` rather than only D-Bus-activated ones.

### Every app has a widget mode (2026-07-28)

- **Two surfaces, one app.** Every built app now has a desktop surface (the whole application) and
  a **widget** surface (the one glanceable fact). Mark them `.desktop-only` and `.widget-only` and
  the OS shows exactly one — before the app's own code runs, so there is no flash of the wrong
  view. `window.appSurface` = `{mode, size, widget, desktop}` for anything that needs to branch in
  JS, and both views read the same `appData` state.
- **S · M · L, chosen while editing.** App Studio gains a size picker beside *Pin to Desktop*:
  Small (260×170), Medium (340×240) or Large (460×340). The size belongs to the *app*, not to a
  placement, so it looks the same wherever it is pinned; changing it resizes every pinned copy.
  *Preview widget* renders the widget surface at exactly that size, so "does it still read at S?"
  is answered before pinning. A widget's own right-click menu offers the three sizes too.
- **The builder builds both.** Generated apps are now required to ship a widget view — a KPI tile
  or two short lines, never a table or a form — readable and complete at S.

### A session that behaves like a session (2026-07-28)

- **External apps launch again in session mode.** "Launching…" and then nothing: the
  server is started by systemd at login, so its environment has no `WAYLAND_DISPLAY`,
  `DISPLAY` or session bus — every GUI app it spawned died the instant it tried to open
  a window. Launches now go through the compositor (`swaymsg exec`), which hands the
  child the session's own environment, and sway itself imports that environment into
  systemd and D-Bus so activated services (portals, file choosers) can open windows too.
- **The desktop fills the screen.** Chromium only applies `--class` to XWayland, so under
  native Wayland the shell arrived with the browser's own app_id and missed every rule
  written for `agentos` — leaving it floating at a default size. The shell is now found
  by its command line (the process pointed at our port) and anchored as the tiled,
  borderless base layer, with every native window floating above it.
- **Display settings.** System Settings → Displays sets resolution, refresh, scale,
  rotation and on/off per output — and the layout is written to a compositor drop-in, so
  it survives logout instead of lasting until you close the lid. (The persistence block
  was there but sat after the `return`; it never ran.)
- **Keyboard & Mouse.** A new settings tab for keyboard layout and variant, repeat delay
  and rate, tap-to-click, natural scrolling, disable-while-typing and pointer speed —
  applied to the live session immediately and kept for the next one.
- **The pieces a Wayland session is expected to have.** The generated sway config now
  starts the desktop portals (screen sharing, native file dialogs), a polkit agent, the
  secret service, your `~/.config/autostart` entries, and a removable-media agent so a
  USB stick mounts by itself. Play/pause, next and previous keys drive whatever is
  playing, volume and brightness keys are answered by AgentOS itself so the on-screen
  feedback matches, Print takes a screenshot — and a full-screen window inhibits the idle
  lock, so a film no longer gets interrupted.
- **Night light.** System Settings → Displays warms the screen between hours you choose.
  Off unless you ask for it, and it survives reinstalling the session.
- **Every window has menus.** File · Edit · View · Window · Help sit in the menu bar for
  the focused window — new window, find, screenshot, close; undo/cut/copy/paste/select
  all against whatever holds the caret; full screen, maximize, the agent panel, Spaces;
  tiling, move-to-desktop and every other open window; shortcuts, the manual, about.
  Apps add their own entries (Files: go to root, go up, copy path; Terminal: clear, copy
  selection) and they merge into the standard menus rather than replacing them. Menus are
  rebuilt when focus changes and recomputed when opened, so they always describe the app
  as it is right now.


The theme: **the agent stops being an app.** Until now the AI lived in a Chat
window; every other surface was point-and-click. Now there is always somewhere
to talk — on the desktop and inside every single application.

- **The build model is your choice, not a ranking.** App Studio used to rank models by a
  hardcoded list of names — which had no `gemini` in it, so a machine with a Gemini key
  built with a local 9B instead. That ladder is gone. Authority now runs: the model picked
  for this build → **Settings → Agent → Build model** → your default model. AgentOS never
  substitutes another model on its own, and when a build produces nothing it *asks* —
  "gemma4:12b did not produce an app. Run it again with: [model] [Retry]" — instead of
  silently switching. A model you pick also stays picked when the provider list is
  momentarily missing it ("unavailable right now" rather than a quiet reset).
- **A build no longer throws away work.** If the model writes the finished app in a
  ```html block without calling `create_app`, AgentOS builds it from that block instead
  of failing.
- **Stop the agent from anywhere.** **Ctrl+.** halts every running turn and any build,
  from any app, any window, even mid-sentence in a text field. Every surface that can
  start a turn can now stop one: the AI bubble grows a ◼ while it works, a copilot
  panel's send button becomes ◼, and an omnibar answer card shows Stop while it thinks.
  Anything queued behind the stopped turn is dropped too.
- **The agent notices its own loops.** The same tool called with identical arguments four
  times in one turn ends it: "that is a loop, not progress" — instead of quietly burning
  the whole step budget.
- **The prompt bar sits behind your windows.** It lived on top of everything, covering a
  maximized app. It now belongs to the desktop layer — a window covers it — and
  **Ctrl+Space, Ctrl+K, or a double-tap of Ctrl** summons it to the front (over full
  screen too). Esc or a click elsewhere drops it back behind your work; an answer card
  stays up until you dismiss it.
- **Arrow keys drive the desktop.** Ctrl+← / Ctrl+→ walk the desktops (wrapping),
  Ctrl+Shift+← / → carry the focused window across and follow it there, Ctrl+↑ opens
  Spaces, and Ctrl+↓ organises what's in front of you: tile → cascade → exactly back
  where they were. All seven are rows in the editable shortcut table, and they stand
  aside while you're typing — though an *empty* prompt bar no longer counts as typing,
  so the shortcuts work on a fresh desktop where the bar holds the caret.
- **Each desktop decides for itself whether it carries the deck.** Desktop 1 is the
  launcher; every other space starts clear, so windows get the whole canvas to be moved
  and arranged in. Ctrl+Shift+D (or the ▾ handle, which stays reachable on a cleared
  space) toggles the deck for the desktop you are on, and the choice is remembered
  per desktop.
- **The copilot is silent until you ask for it.** A window no longer opens with a chat
  panel attached: the ✦ fades in only on the focused/hovered window, and the panel opens
  on demand — click it, or press Ctrl+Shift+Space, which works in full screen too.
- **The prompt bar takes pictures.** Paste or drop an image into the bar, or press the ▣
  button to capture the screen, and the shot rides along with your question (thumbnails
  above the bar, up to four, downscaled so a turn stays light). Asking with no text but
  an image just asks "What do you see here?".
- **Wallpaper generation survives a rate limit.** Pinning a provider (Settings → Image
  generation) meant a Google 429 was fatal and surfaced as a bare "google429". The pinned
  provider is still tried first — now with one retry — but a rate limit or outage falls
  through to the remaining providers and the result says so ("came from the free service").
  Errors carry the API's own explanation instead of a status code, Imagen models are
  supported (`:predict`, aspect ratio) alongside Gemini's `:generateContent`, and
  Personalize shows failures in a readable dialog rather than a vanishing toast.
- **Gemini tool calls work again.** Google signs every function call with a
  `thought_signature` and rejects the *next* request with HTTP 400 if it isn't replayed
  ("Function call is missing a thought_signature… position 4"). Provider baggage on a
  tool call is now captured while streaming and echoed back verbatim with the history.
- **A saved API key is never shown again.** Keys were masked server-side but the mask
  was rendered back into an editable field. A stored secret is now a locked chip
  ("saved ••••4MNQ") with a Replace button — nothing sensitive sits in the DOM, and a
  mask can never be echoed back over the real key.
- **Desktops are spaces you can organise.** F3 (or Ctrl+↑) opens Spaces: every desktop
  as a live mini-map card at the top, the current desktop's windows scaled below.
  Drag a window onto a card — or onto a pager button — to move it; click a card to
  switch; ＋ adds a desktop and ✕ removes one (its windows move, never vanish).
- **Real window control.** Right-click any title bar for Full screen · Maximize ·
  Minimize · Tile left/right/centre · Move to Desktop N · New window · Close. Per-window
  full screen covers the menu bar and dock (Esc or F exits), and the pager now shows
  which desktops have windows, with the app names in the tooltip.
- **Settings is a real preferences app.** The endless scroll of full-width inputs is
  gone: a category rail (AI providers · Agent · Locale · Shortcuts · Voice · Appearance ·
  System), preference GROUPS as cards, and rows that read label + description on the
  left, control on the right — with proper toggle switches instead of bare checkboxes.
  Search still spans every category. Two reusable primitives (`pGroup`/`pRow`) back it,
  so other panels can adopt the same grammar.
- **App windows are opaque again.** Window bodies were translucent glass, which made a
  settings form sit unreadably on top of the wallpaper. Glass now belongs to chrome
  (bar, dock, popovers, deck); content windows are solid.
- **External apps show up in session mode.** The server is normally started by systemd
  at login, so it never inherited `$SWAYSOCK` — and the AgentOS session reuses that
  server, which therefore reported `hosted` forever and listed no native windows. It now
  discovers the compositor socket for its own user, verifies the compositor really is
  the AgentOS session (reading its environment), attaches **late** when the session
  appears, and tells the shell to re-read its capabilities. Verified against a real
  nested sway: the same server flipped hosted → de without restarting and listed a
  launched app.
- **One glass material across the shell.** The deck groups, widgets, answer cards,
  the prompt bar, the launcher list and the AI bubble all draw from a single recipe
  (`--glass-tint` / `--glass-blur` / `--glass-edge`): a translucent tint over a 30px
  saturated blur with a hairline of light along the top edge — and a matching light-mode
  variant. Desktop widgets are glass now too: an app pinned as a widget renders with a
  transparent page (`?surface=widget`), so the wallpaper reads through its content
  instead of a flat slab sitting on it.
- **AgentOS knows where and when you are.** A new Locale record (country, timezone,
  language, city, units, 12/24h) is detected from the machine — timezone decides the
  country, so an en_US locale in India no longer reads as "United States" — confirmed
  by the agent during first run, editable in Settings → Locale. It reaches the agent's
  system prompt ("localise news, weather, prices, holidays, units… never assume the
  US"), renders the prompt's clock in your timezone, drives the menu-bar clock, and is
  exported into the AgentOS session (TZ/LANG/LC_*) so native apps agree with it.
- **The desktop is wallpaper again — apps live in the deck.** Bento groups of app
  tiles sit above the prompt bar and **claim the desktop space they need**: groups wrap
  into rows and grow upward from the bar (scrolling only once they hit the menu bar), so
  nothing is clipped off-screen at any window size. Rename, reorder, create ("＋ New
  group") and move apps between groups by right-click. It shows on a bare desktop and
  steps aside the moment you're working in a window; Ctrl+Shift+D or the ▾ handle
  collapses it entirely and pins that choice.
- **Widgets choose where they live**: free on the desktop, as a card in the deck,
  in the strip beside the prompt bar, or shrunk into the menu bar — right-click a
  widget's header to move it.
- **An AI presence bubble sits bottom-right** whenever a turn is running anywhere
  (a copilot panel, the omnibar, a background task) and after a reply you haven't
  read; one click opens that conversation in Agent Chat.
- **Shortcuts are a table you can edit** (Settings → Shortcuts): click a binding,
  press the keys. Session-marked shortcuts are also written into the compositor,
  so they keep working while a native window holds the keyboard — Alt+Tab included.
- **Turns finish the job.** The agent no longer ends by announcing work it never did
  ("Let me fetch some top stories:") — a dangling lead-in, or a tool that failed while
  the reply stayed silent about it, gets one push for the actual deliverable. And the
  system prompt now forbids inventing credentials: a fabricated API key only ever
  returns 401, so keyless sources (RSS, public endpoints) or a connected MCP server
  come first, and a missing key is stated plainly instead of guessed.
- **Empty replies are gone.** A thinking model (qwen3.5:9b here) can spend an entire
  reply in its thinking channel and return no text and no tool call — the turn used to
  end with a silent blank bubble. The agent now retries once with thinking off and, if
  it is still empty, says so instead of showing nothing. A queued ask can also stop the
  turn ahead of it ("Stop current & send") so a wedged turn can never trap the bar.
- **Asks queue instead of being dropped.** A second question while the agent is
  busy now waits its turn (and says so) rather than bouncing off a toast.
- Agent Chat no longer opens itself at login — the prompt bar is the way in, and
  answer cards no longer dump the model's raw reasoning.
- **The omnibar is the launcher too** — the old command-palette overlay is gone,
  so there is exactly one prompt surface. Ctrl+Space / Ctrl+K / Alt+Space pops
  the bar itself (it grows, focuses, selects) with results above it; typing
  anywhere on the desktop lands in it. **Enter launches** what you named —
  asking is the default only for question-shaped input — **⇧Enter** always asks,
  and **Alt+1…9** quick-launches a result row (or the Nth dock app when the list
  is closed). Ranking is name-first, so scattered-letter noise no longer buries
  the app you typed.
- **The omnibar.** A slim glass bar floats above the dock, always. Its orb
  breathes while idle and pulses while any turn runs. Start typing anywhere on
  the desktop and the keys land in it. The intent grammar reads as you type
  (a ghost row offers "Open Terminal" / "Volume 30" — Tab accepts); Enter sends
  to the agent and the answer streams into a card that rises above the bar —
  markdown, live tool cards, inline approvals — with one-click escalation to
  the full Chat window. All omnibar turns share one persistent **Desktop
  thread**. Quick asks from the palette now route here instead of opening Chat.
- **Every app has its agent.** A ✦ button in every window's title bar slides
  open a copilot panel: a compact conversation scoped to THAT app. It knows
  what the app is showing (a per-app `context()` line — current folder, active
  settings tab, selected Studio app, live CPU numbers…), speaks with the app's
  starter prompts ("Fix my wifi", "What's eating my RAM?", "Clean up outdated
  memories"), acts through the full tool set, and the app **refreshes itself as
  the agent's tools run**. Each app keeps ONE persistent thread
  (`origin=copilot:<app>`), grouped under **Copilots** in Chat's sidebar — the
  Files agent remembers last week's conversation about your files.
- **Visible hands.** When the agent touches an app — opens it, closes it,
  generates a wallpaper, edits an app in Studio — that window and its dock icon
  glow. You watch the OS being operated.
- **Agentic empty states.** Empty panels now invite action: "No memories yet →
  ✦ Ask Aria", "Nothing scheduled → ✦ set up a useful daily schedule".
- **User-built apps get the same.** The injected runtime ships
  `appCopilot.mount({starters})` — a one-call resident agent widget (corner ✦,
  conversation panel, acts via appAgent under the app's own grants) — and the
  builder persona mounts it in every generated app by default.
- Plumbing: chat-event **sinks** let any surface render any conversation's live
  stream (Chat, omnibar cards, copilot panels — simultaneously); `run_chat`
  accepts per-surface context (sanitized, capped) appended to the system
  prompt; conversations carry an origin end-to-end; the menu-bar spinner now
  reflects every running turn, not just the visible chat.

Tests: 230 passing.

## The living-desktop release (2026-07-26)

The theme: **truly agentic, and it moves like a Mac.** Two gaps closed at once —
the desktop finally behaves like a physical place (motion, materials, real window
management), and the agent finally has hands on the whole machine (every UI
capability is now also a PDP-gated tool, the launcher routes language to actions,
and the OS can start turns of its own).

### The experience (Mac-class motion & materials)
- **UI modularized**: `ui/index.html` is now assembled from `ui/src/` (14 CSS + 32 JS
  modules) by a zero-dependency build step (`python -m agentos.ui.build`); the shipped
  artifact is unchanged in kind — one file, served as before. A test keeps it fresh.
- **Design tokens**: type ramp, spacing, radii, a 5-step elevation ladder, motion
  durations/curves, mode-flipping hairlines/scrims — and the old 27 ad-hoc font sizes /
  17 radii / 43 shadows normalized onto them. Inter (OFL) ships as the UI typeface.
  `prefers-reduced-motion` honored globally; `:focus-visible` ring; light mode
  systematized.
- **Windows are things now**: they zoom out of their dock icon on open, back into it on
  minimize/close, FLIP-animate between maximize states, lift while dragged, and snap to
  edges (halves/quarters, top = maximize) with a live preview ghost. 8-way resize handles
  replace the browser's corner grip. Files & Terminal are multi-instance ("New window"
  in the dock menu). z-order renormalizes; the switcher stays macOS-style (icons).
- **The dock magnifies** — continuous neighbor falloff under the pointer — and bounces
  on launch. It auto-hides under a focused maximized window (bottom-edge peek restores).
- **Exposé** (F3 / Ctrl+↑): every window on the desktop, live, FLIP-scaled into a grid.
  Virtual desktops slide instead of teleporting; themes crossfade via View Transitions.
- **Every popover animates from its anchor** (context menus, power menu, notification
  center, Control Center) and **`window.confirm`/`alert`/`prompt` are gone** — replaced
  by AgentOS sheets (`osConfirm`/`osAlert`/`osPrompt`) everywhere, including power
  actions and factory reset. Toasts stack properly. Quick Settings became a real
  **Control Center popover** on the tray (the app window remains available).
- The menu bar shows the **focused app's name**; power menu drops emoji for clean labels.

### Boot & identity continuity
- **The 30-second void is dead**: the session launches the renderer immediately on a
  local branded splash (`~/.agentos/boot.html`) that probes the server with an image
  beacon and hands off the moment it answers — with live status text and a named
  failure state after 90s. The in-page splash now dismisses on actual readiness
  (config + platform + setup loaded), not a 900ms timer.
- **Wallpaper continuity**: changing the wallpaper now updates the compositor
  background *and* the swaylock image live (`session.apply_wallpaper_live`) — no more
  drift until the next `install-session`.
- **swaylock is branded** (teal ring, wallpaper fill, correct error colors);
  the cursor theme is pinned (compositor + XWayland); an optional **AgentOS plymouth
  boot theme** ships as a consent-gated component (`plymouth-theme`, script install).

### Agent hands (the parity law)
- Every capability the UI has is now a tool: `desktop_state`, `control_desktop`
  (open/close/focus AgentOS apps, switch desktops, apply themes — via a new
  server↔shell command channel), `manage_window`, `list_themes`, `wifi`, `bluetooth`,
  `set_brightness`, `audio`, `power_profile`, `lock_screen`, `power_action`
  (**always asks**, even at full autonomy), `take_screenshot` (the image goes to the
  model — the agent can *see* the screen), `list_notifications`, `search_files`,
  `create_trigger`. 75 tools total, all PDP-gated.
- The system prompt now carries a live **machine-state line** (focused window, battery,
  network, volume, unread notifications) — cached, time-boxed, prompt-cache-friendly.

### Language as the primary input
- **Palette v2**: a local intent grammar turns "open terminal", "volume 30",
  "brightness 60", "make it dark", "theme nord", "lock", "screenshot", "wallpaper of a
  quiet harbor", "desktop 2", "dnd off", arithmetic — into direct actions with inline
  rows (still one keystroke from "Ask {agent}"). Misses fall through to `POST
  /api/intent` (model-classified, 6s cap) which appends a suggested action.
- **Semantic search everywhere it counts**: a lazy mtime-aware embedding index over the
  workspace + docs (`agentos/search.py`, Ollama embeddings, substring fallback) behind
  `GET /api/search`, the `search_files` tool, and a meaning-search box in Files.

### The OS initiates (proactivity)
- **Event triggers** join the scheduler: `notification` (substring/regex),
  `file_change` (mtime polling), `login`, `idle` — each with a cooldown, created by
  the user or the agent (`create_trigger`), running headless turns tagged by origin.
- **Notification intelligence**: AgentOS *is* the notification daemon in de mode, and
  now the agent reads what it hears — a gated idle-time triage pass scores importance,
  groups, and writes a **"For you" digest** pinned atop the notification center.
- **"While you were away"**: a briefing composed on login/unlock when there's material,
  delivered as a desktop card. The knowledge loop may float **at most one suggestion**
  (24h quiet after dismissal), also as a card.
- **The metric exists now**: `/api/lifecycle` reports `initiative` — % of turns
  initiated by the OS over 7 days.

### First-run & apps are agentic
- **The wizard is a conversation**: two minimal screens (name, brain), then the *named
  agent takes over* — streaming in-character lines (`POST /api/setup/say`, canned
  offline fallback) with inline choice chips for autonomy, autostart (replaced in de
  mode by "this is your desktop now"), wallpaper presets and voice. Fully offline-safe.
- **appLLM v2**: user apps get `appLLM.stream`, `appChat(.stream)`, `appAgent` (a
  5-step tool loop under the app's own principal), and `appContext()` — all app-token
  authed and PDP-enforced. The builder persona teaches the new floor: stream anything
  user-visible; Quick Notes reference app updated to match.

Tests: 221 passing (build freshness, tool parity, proactivity gates, semantic search,
setup/appLLM v2, plus the whole existing suite).

## Boot-to-AgentOS release (2026-07-25)

The theme: goodbye GNOME. AgentOS installs as a real **Wayland login session** — its own
compositor engine, window management, settings, notifications and lock screen — while
staying 100% non-destructive: your existing desktop is one logout away, and hosted mode
is unchanged.

### The platform layer (one UI, four backends)
- New `agentos/platform/` — a capability contract (`windows.manage`, `net.wifi.join`,
  `brightness.set`, …) with four backends: `linux_de` (AgentOS **is** the session),
  `linux_hosted` (today's guest mode, behaviour-identical), `macos`, `windows`.
  `host.py` is now a thin facade; every existing endpoint keeps its exact shape.
- The UI never asks "what OS?" — it loads **`GET /api/platform`** once and renders per
  capability. Unavailable controls grey out with a sentence explaining why and, where an
  optional component would fix it, an Install… button.
- Run modes `de` / `hosted` / `kiosk`, auto-detected from how the session was started
  (`AGENTOS_SESSION` + `SWAYSOCK`), pinnable via `desktop.mode` / `agentos session mode`.

### The Wayland session
- `agentos install-session` now installs a **Wayland session** (sway as the invisible
  compositor engine — no bar, no keybinds, MIT-licensed) selectable at the login screen;
  `--x11` keeps the legacy kiosk; `--remove` uninstalls. The generated session starts the
  server *inside* sway so it inherits `$SWAYSOCK` and knows it owns the desktop.
- `agentos install-session --autologin`: true boot-to-AgentOS — display manager disabled,
  tty1 auto-login into the session. Prints the escape hatch (Ctrl+Alt+F3 →
  `--remove --autologin`) before touching anything; refuses over SSH without `--force`.
- Idle & lock: swaylock themed with your wallpaper; swayidle locks after
  `desktop.idle_lock_secs`, blanks outputs, locks before sleep, answers the ⏻ menu.

### Real window management on Wayland
- New `agentos/compositor.py` — sway/i3 IPC client: list/focus/close/float windows, move
  between workspaces, configure displays (mode/scale/rotation/enable), subscribe to
  events. Replaces the wmctrl dead-end that Wayland killed.
- The taskbar switches from 3-second polling to **compositor events**; right-click a
  native window for focus/float/move-to-desktop/close.
- New endpoints: `/api/windows/move`, `/api/windows/floating`, `/api/wm/workspaces`,
  `/api/wm/outputs`.

### System controls without gnome-control-center
- New `agentos/hostctl/` speaking **D-Bus** (dbus-fast, MIT — new dependency) to the
  distro's own daemons: NetworkManager (wifi **scan/join/forget**, airplane), BlueZ
  (**pair/connect/trust/remove**, device battery), UPower + power-profiles-daemon,
  logind (lock/suspend/brightness — no sudo, no prompts), PipeWire (`pw-dump`/`wpctl`:
  output/input switching, per-app volume), sysfs+logind+ddcutil brightness.
  Wifi passphrases travel over the bus, never a command line.
- New **System Settings** app: Network, Bluetooth, Displays, Sound, Power, Session &
  Mode, Components. Quick Settings rebuilt around capabilities (brightness sliders,
  output picker, power profiles, DND). All new control endpoints are app-blocked via the
  privilege guard.

### Notifications
- New `agentos/notifications.py` claims `org.freedesktop.Notifications` **in DE mode
  only** (DO_NOT_QUEUE — it can never fight GNOME for the name in hosted mode): native
  apps' notifications arrive as toasts + a new bell/notification center with
  do-not-disturb (critical urgency cuts through).
- Screenshots: `POST /api/screenshot` (grim/slurp, full or region) → `<workspace>/Screenshots`.

### Packaging with a licence gate
- New `packaging/audit-licenses.sh`: build-time assertion that everything shipped is
  permissive (MIT/BSD/Apache/ISC). It caught real ones: wl-clipboard is GPL-3 (dropped
  from Depends), xdg-desktop-portal is LGPL (demoted to interface-only). Generates the
  apt-dependency table in `THIRD_PARTY_NOTICES.md`.
- New `packaging/build-desktop-deb.sh` → **`agentos-desktop`**, a 4KB additive
  metapackage: Depends strictly permissive (sway stack), Recommends the distro's GPL
  daemons, Suggests the rest. postinst changes nothing about the default session.
- New `agentos/components.py` + Store-style consent flow (`/api/components`): what we
  can't ship (chromium is snap-only; ddcutil, wl-clipboard, power-profiles-daemon are
  copyleft) is offered with its licence shown, installed only on an explicit yes
  (sudo -n → pkexec → hand you the exact command).

### Guided installers for Linux, macOS and Windows
- One downloadable installer per OS, each a wizard that decides where AgentOS goes and
  how it starts — and that **offers what the system doesn't have yet** (Python, a shell
  renderer, the sway session stack, Ollama, bubblewrap, git, node…), installing each
  missing piece only when picked:
  - **Linux** `AgentOS-Setup-<ver>-linux-x86_64.run` — self-extracting (no makeself
    needed), whiptail wizard with plain-prompt and `--unattended` fallbacks; system
    (.deb) or user (`~/.local`) install; components include the login-screen session
    and boot-to-AgentOS (with the double-confirm + escape hatch).
  - **macOS** `AgentOS-Installer-<ver>.command` — double-clickable, native osascript
    dialogs; missing Python routes through Apple's Command Line Tools prompt; plus
    `packaging/macos/build-macos-pkg.sh` for the real `.pkg` choices wizard (runs on a
    Mac; core + open-at-login choices, repair.sh for the no-Python case).
  - **Windows** `packaging/windows/agentos.nsi` — NSIS MUI2 wizard (licence,
    components: Start Menu / desktop shortcut / start-at-sign-in / Ollama, directory,
    finish-and-launch), cross-built from Linux with `makensis`; `bootstrap.ps1` finds
    Python 3.10+ or installs it via winget / python.org, builds the venv, writes
    console-free launchers; per-user install, no UAC; uninstaller keeps `~/.agentos`.
- `packaging/build-all.sh` builds everything the current machine can and says exactly
  what was skipped and why. Install-time wizards own placement/startup choices; the
  existing first-launch wizard keeps owning product setup (name, model, autonomy).

### Doctor, docs, tests
- `agentos doctor` gained a desktop section: run mode, session entries, sway +
  `$SWAYSOCK`, renderer, NVIDIA `nvidia-drm.modeset`, and each D-Bus backend.
- New `docs/desktop-environment.md` (modes, install, autologin + escape hatch,
  architecture, licence policy, honest limits); updates across installation/desktop/
  troubleshooting docs.
- 60 new tests: platform contract (every backend answers every capability, with a reason
  when unavailable), session generation + autologin safety rails, compositor IPC against
  a fake sway serving the real wire protocol, hostctl parsers, the notification daemon
  over a real private D-Bus (which caught the request_name queueing bug), and the
  component consent mechanics.

Deferred, honestly: an on-screen keyboard for native apps (needs an MIT
`zwp_virtual_keyboard_v1` client), PIN-confirmation bluetooth pairing (needs a pairing
agent), and the AgentOS-rendered lock screen (`ext-session-lock-v1` — the natural first
piece of an in-house compositor).

## Unreleased — the app-store & IO-gates release (2026-07-24)

The theme: the store discovers the world's MCP ecosystem, and permissions learn *where*
a call comes from — plus the desktop grows real session controls.

### App Store = MCP discovery
- **Store → Discover** searches the public MCP registry (registry.modelcontextprotocol.io):
  thousands of community servers, normalized into one-click installs (npm→`npx`,
  PyPI→`uvx`, remote→`http` incl. header templates like `Bearer {key}`; results deduped
  across published versions). Nothing installs silently — every install goes through a
  "discovered X, build around it?" consent step; servers whose required keys aren't
  supplied are written **disabled** with placeholders.
- **Search is as-you-type and instant**: the upstream registry API takes 15-25s per
  request, so the whole catalog (`version=latest`) is synced into a local index in the
  background — saved page-by-page to `~/.agentos/mcp_index.json`, refreshed daily — and
  searches run against it in ~1ms. While the first sync runs, the Discover tab shows
  results growing ("indexing the registry — N servers so far…") and re-queries on a
  timer; stale keystroke requests are aborted.
- Agent tools to match: `discover_mcp_servers(query)` (read-only) and the approval-gated
  `install_mcp_server(registry_name, env)` — the agent proposes, the user disposes.
- **MCP Registry** (`mcp_registry` table, `GET /api/mcp/registry`): every installed server —
  discovered, manual (`add_mcp_server`), or app-package prerequisite — becomes a first-class
  record: origin, package info, status, doc.
- **Auto-generated documentation**: each registry entry gets a manual page under
  `~/.agentos/docs/mcp/<name>.md`, served into the **Docs** app alongside the built-in
  manual and refreshed with the live tool list when the server connects. 📖 buttons in the
  MCP app jump straight to it.
- After a Discover install, the Store offers to **build an AI-native app around the new
  server** in App Studio, permission manifest pre-scoped to `mcp.use · mcp:<name>/*`.

- **Deep discovery — when the registry isn't enough, the system widens the net**:
  sparse results auto-trigger a parallel sweep of npm and GitHub (deduped against the
  registry). npm finds install like any other server (`npm:<package>`, verified against
  the npm registry at install time); GitHub-only repos get a **🤖 Set up with AI**
  button — the agent reads the repo, derives the run command and keys, and connects it
  via `add_mcp_server`, approval-gated end to end. The `discover_mcp_servers` tool does
  the same widening on its own.
- **Apps are renameable**: `PUT /api/apps/{id}` (name/icon/description; id — and with
  it data, versions, grants, widgets — stays put), a ✏️ on every App Studio row, and a
  right-click menu on user-app desktop icons (Open · Rename · Edit in Studio · Delete).
- Store-triggered wrapper builds now ask for a **compact single-screen MVP** (local
  models were streaming multi-hundred-line suites for minutes, which read as hung).

- **Professional builds — a design system every app gets for free**: an OS-matched
  stylesheet (cards, rows, responsive grids, KPIs, tables, buttons, empty states,
  spinner) is injected into every app page (top of `<head>`, so an app's own CSS still
  wins). The App Builder now composes with those classes instead of inventing layout
  CSS — the thing weak local models are worst at — under hard rules (no absolute/fixed
  layout, no rotated text, no stretched buttons, labels on every input), and the build
  linter flags violations into the repair pass.
- MCP stdio noise fix: servers that print banners/console.table to stdout no longer
  spam a traceback per line ("Failed to parse JSONRPC message") — the stream
  self-recovers and that specific noise is filtered.

### Permissions: IO gates (surface scoping)
- Every turn/tool call now carries its **surface** — `gui`, `tui`, `telegram`, `api`,
  `task` — wired through the web desktop, TUI, Telegram bridge, scheduler and `/api/tool`.
- Grants gain a `surfaces` scope (default `*`): a rule permitted on all surfaces flows
  everywhere; a scoped rule only applies on its gates. Consent that exists only for other
  surfaces ⇒ the call is **denied with rule `io-gate`** and logged (policy + error entries).
- Permissions app: ⛩ gate badges on every rule (click to rescope) and an IO-gates picker in
  the Attach composer; `POST/PUT /api/grants` accept `surfaces`.

### Telegram channels
- The bridge now receives **channel posts** (`channel_post` updates): add the bot to a
  group or as a channel admin and the chat registers in the Telegram app — blocked until
  you permit it there, like every other chat. Telegram is a first-class IO gate.

### Desktop as the DE
- **Power menu (⏻) in the menu bar**: lock, restart AgentOS, suspend, log out, restart,
  power off — confirmed in the UI, executed via `loginctl`/`systemctl` (macOS: `pmset`/
  System Events) through `POST /api/power`. Apps are hard-blocked from it; the agent's
  shell still cannot shutdown/reboot. First step toward booting straight into AgentOS.
- **AI-native by default**: the App Builder persona now requires a real `appLLM` feature in
  every app it ships, and store templates lead by example (Quick Notes gained AI
  summarize/tidy on the natively selected model).

## Unreleased — the lifecycle release (2026-07-14)

The theme: from prototype to product. Chat and builds are now *reliable*, the full
Train · Test · Operate · Build · Ship · Manage lifecycle lives under one roof, and the OS
can check its own environment.

### Reliability (the "it hangs" class is gone)
- Chat turns and App Studio builds are **global and reconnect-safe**: events broadcast to
  every client, a `state_sync` on (re)connect re-attaches a reloaded page to running work,
  and every turn/build is guaranteed a terminal event on every exit path.
- **Real cancellation**: Stop first asks nicely, then cancels the task — which closes the
  provider's HTTP stream, the only thing that interrupts a model still evaluating a prompt.
- **First-token watchdog + heartbeats**: while a local model loads/evaluates, the UI shows
  "waiting for the model — Ns" instead of dead air; after a configurable timeout it fails
  loudly (`first_token_timeout`, default 180s).
- **Prompt-cache fix**: the timestamp moved from the first line of the system prompt to the
  last — local models no longer re-evaluate the entire (large) prompt every turn.
- **Ollama options**: explicit `num_ctx` (default 24576) instead of the silent 2–4k default;
  per-request `keep_alive` (default 30m) so a server-wide `OLLAMA_KEEP_ALIVE=-1` can't pin
  models into VRAM forever; optional thinking-channel switch.
- SQLite hardened: WAL + busy_timeout. Pre-bind port check: a second instance exits cleanly
  *before* spawning services (no more crash-loop wars); systemd units get restart backoff.

### App Studio v2
- **Truncation detected and handled**: providers surface finish reasons; text output cut at
  the token limit auto-continues (bounded); truncated tool-call JSON returns actionable
  guidance instead of a silent retry loop; Anthropic `max_tokens` is configurable (32k for
  builds) instead of hardcoded 8k.
- **Completeness validation before install**: structural checks (unclosed tags/scripts,
  content after `</html>`, JS leaking as visible text) gate every generated app, feed one
  repair pass, and anything unfixed ships as an explicit warning — never a silent success.
- **Local-model build mode**: Ollama models build without tool-calling (several local
  templates silently swallow large tool payloads) — output contract + `​```html` extraction +
  validation; announcement-only replies get one direct nudge; failure-retry only ever
  escalates to a *cloud* model (never a bigger local one).
- Timeouts are reported as timeouts (not "cancelled"); failed tool calls are visible in the
  build log; builds survive reloads via `GET /api/build/status`.

### The lifecycle
- **Mission Control** app: all six pillars — Train, Test, Operate, Build, Ship, Manage — one
  live screen with deep links (`GET /api/lifecycle`).
- **Train**: TrainForge integrated as a managed loopback service + the **Train** desktop app
  (datasets, LoRA fine-tuning, live metrics, model endpoints, HF publishing) + five `train_*`
  agent tools incl. Autopilot.
- **Test**: a real pytest suite (`tests/`), a `run_tests` agent tool, and a **test gate on
  self-modification** — the OS refuses to restart onto source that fails its own tests.
- **Ship**: structured git tools (`git_status/log/diff/init/commit/branch/remote/push/pull/
  clone`), GitHub PAT integration (Settings → GitHub; token env-injected, never logged),
  `export_app_to_git` (app → project folder → repo → GitHub), and `git` removed from the
  blanket-safe shell list (read-only subcommands stay free; pushes/resets ask).
- **`agentos doctor`**: port conflicts, duplicate instances, crash-looping units, Ollama
  reachability/VRAM pinning/network exposure, DB integrity, companion checks.

### Companion agents, self-healing, auto-fetch
- **Hermes integration** — AgentOS interoperates with a local Hermes install: `hermes_status`,
  `hermes_ask` (delegate a task to Hermes like a cross-product subagent), and `hermes_send`
  (deliver through any platform Hermes is paired with — WhatsApp/Slack/Discord/Signal),
  surfaced in Mission Control's Operate lane.
- **Hermes as a wrapped engine** — AgentOS is now a control surface over Hermes, not just an
  interop layer:
  - **Engine selector in chat** — the model dropdown offers "🜁 Hermes agent"; picking it routes
    that conversation's turns to Hermes (with AgentOS's working indicator, cancellation, and
    persistence) instead of the built-in Aria agent. It's a per-turn choice, never persisted as
    the global default (background tasks keep their real model).
  - **Download from inside AgentOS** — the new **Hermes app** downloads Hermes (MIT, from
    `hermes.repo`), provisions its venv, and symlinks the CLI, streaming progress.
  - **Config editor** — read/edit/save `~/.hermes/config.yaml` in the Hermes app (models,
    providers, toolsets, personalities), YAML-validated before save with a `.bak` kept; API keys
    in `.env` are never shown or touched. Gateway start/stop and update controls too.
  - Added PyYAML as a dependency so config edits are validated, not silently accepted.
- **TrainForge auto-fetch** — if the training service isn't on disk, the Train app (and the
  agent) clones it from `trainforge.repo` and provisions it via `run.sh` (venv + deps + GPU
  stack), with live download/install progress in the UI. Configured path that's gone empty
  falls back to detection/fetch instead of erroring.
- **`agentos doctor --fix`** — auto-remediates the safe items: stops a crash-looping unit,
  releases VRAM-pinned Ollama models, sets the DB to WAL; prints exact sudo steps for the
  rest (Ollama `0.0.0.0` exposure). Doctor now also reports Hermes and the fetchable Train
  service, and suggests `--fix` when it finds something.

### macOS
- **Folder sandbox on macOS** — `run_command` is now jailed on macOS too, via `sandbox-exec`
  (writes confined to the workspace + tmp/caches; parity with bubblewrap's guarantee that the
  agent's shell can't modify files outside the workspace). Previously macOS had no bwrap so
  commands ran unjailed.
- **Chat liveness** — a running turn always shows motion: an elapsed-time "working" indicator
  between and after tool calls, and streamed text forces a compositor repaint — fixing the
  macOS symptom where a reply only appeared after switching chats/tabs. Model heartbeats now
  render even once the assistant bubble exists.
- `/api/system` (Task Manager, TUI System tab) is now cross-platform: sysctl/vm_stat/`ps -r`
  on macOS instead of `/proc/stat`/`/proc/meminfo`/GNU ps — the TUI no longer crashes with
  "no such file or directory /proc/stat" on Mac.
- MCP servers now spawn reliably from GUI-launched instances (macOS LaunchAgents, Linux
  systemd): `npx`/`uvx` are resolved over an extended PATH (Homebrew, nvm, ~/.local/bin,
  pnpm, bun, cargo) and child processes inherit it; a missing runtime produces a clear
  "install node/uv" error instead of a silent failure.

### Docs & TUI
- New guides: lifecycle, training, git & shipping, TUI, security/threat model.
- TUI chat now streams (line-by-line), shows model heartbeats and failed tool calls, and
  filters the broadcast stream correctly.
