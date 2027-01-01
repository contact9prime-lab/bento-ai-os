# One agent on screen, and the kiosk

Two ways to make a small machine's own screen, like a Raspberry Pi with a 7-inch display,
easy to read and easy to talk to. Both are in *Settings → Appearance → On this screen*, or
`bento face` in a terminal.

![Settings → Appearance → On this screen: one agent, the kiosk, what it listens for, and the wake-word test](screenshots/face-settings.png)

What understands speech is set under *Settings → Voice → Listening*, beside the voice the
agents speak with, because the same key does both. When nothing here can hear, *On this
screen* says so in one line, with a button that takes you there.

![Settings → Voice: the voices it speaks with, and under Listening what understands speech](screenshots/settings-voice.png)

## Chosen during setup

On a machine with a small screen of its own, setup asks both questions, so a Pi with a 7-inch screen is
set up once and never needs Settings. On any other machine they are steps in the Setup app:

- **Choose what this screen shows:** the desktop, or a kiosk that listens; and who is drawn.

![Setup: choosing the desktop or a kiosk](screenshots/onboarding-screen.png)

- **Wake it with your voice:** choose a wake word if you like, press **Listen now** and say
  *"Bento, what time is it?"*. The meter moves while it hears you, this machine turns what it
  heard into text, checks that it starts with a wake word, and answers out loud. The step is
  ticked only when that really happened, so a kiosk nobody could wake never looks finished.

![Setup: the wake word heard and understood on this machine](screenshots/onboarding-voice.png)

On a Pi over SSH, `bento setup` asks the same two things, and `bento face test` records five
seconds from the microphone (with `arecord`, which Raspberry Pi OS has) and checks the same way.
A Pi that was set up from your community's leader (see [New machines](pool.md#new-machines-on-the-network))
gets its screen chosen there and skips these.

## One agent on screen

The Office and the desktop's Crew scene draw only your agent. Your specialists still exist
and still work. When one of them is busy, your agent's desk lights up instead, and the
Office's header says how many work behind it.

![The Office in one-agent mode](screenshots/buddy-office.png)

It is **Auto** by default, which turns it on in Light mode. A Raspberry Pi gets Light mode by
itself, so it gets one agent on screen without being told. Choose **On** or **Off** to decide
for yourself.

## The kiosk

The machine's own screen becomes the Office, full screen, with the microphone on. Say your
agent's name, or a wake word of your own, and what you need: *"Bento, what's on today?"*. The agents work in the Office
while the answer is shown and spoken. For twenty seconds after an answer you can follow up
without the name. Anything else said in the room is ignored and nothing is kept. If you'd
rather it listened to everything, choose *Everything it hears*.

![The kiosk on a 7-inch screen](screenshots/kiosk-answer.png)

On a landscape screen the chat is a column on the right, the full height: the conversation so far
in bubbles, the answer arriving in the last one, and typing and the mic at the bottom. The Office
takes the rest. A Zero says where its words are worked, *◫ on* its hub. A tall or narrow screen
keeps the band along the bottom.

![The kiosk on a 1280x720 screen: the Office on the left, the chat column on the right while the answer is worked on the hub](screenshots/kiosk-chat-column.png)

![The same on a Pi's 800x480 screen](screenshots/kiosk-chat-column-800.png)

### Faces and widgets

The kiosk can wear different **faces**. Tap **◐** in its buttons, or swipe sideways, to change:

- **Chat**: the Office and the chat column.
- **Office**: the Office, the whole screen, with the band along the bottom.
- **Clock**: a big clock, the date and your agent's line.
- **Dashboard**: a grid of widgets.
- **Ambient**: the wallpaper and a small clock.

![The Dashboard face on a 1280x720 screen: clock, your agent, this machine's processor and memory, the network and its hub, a running timer and the Brief](screenshots/kiosk-face-board-1280.png)

![The same Dashboard on a Pi's 800x480 screen, six tiles in two rows](screenshots/kiosk-face-board-800.png)

![The Clock face on 800x480: the time, the date and your agent's line](screenshots/kiosk-face-clock-800.png)

![The Ambient face: the wallpaper, and a small clock in the corner](screenshots/kiosk-face-ambient-1280.png)

The widgets are: **Clock**, **Date**, **Your agent** (what it's doing or last said), **Your agent
says** (its last answer, large), **This machine** (processor, memory, temperature, uptime),
**Network** (the Wi-Fi it's on, and whether its hub answers), **Timer** (+1, +5, Start; it rings
when done) and **Your Brief**. They are drawn by the page itself and tick on one timer, and the
Office stops drawing while a widget face shows, so a Pi stays light.

**＋ New face** makes your own: a name, a layout, and the widgets in the order you tap them, up to
eight. **＋ Build a widget** opens App Studio: any app you build with a widget view can go on a face,
in the same sandboxed frame the desktop's widgets use. Your faces are the machine's, like the rest
of the screen settings, and admins change them in Settings → Appearance → On this screen → Faces
too.

![The faces strip on the screen: Chat, Office, Clock, Dashboard, Ambient, your own Kitchen, and New face](screenshots/kiosk-face-switcher-1280.png)

![Making a face: a name, a layout, and widgets numbered in the order they were tapped, with Build a widget](screenshots/kiosk-face-editor-1280.png)

![The Kitchen face it made: a clock, your agent, a running timer and your agent's last words](screenshots/kiosk-face-kitchen-1280.png)

From a terminal: `bento face faces` lists them, `bento face faces use board` wears one, and
`bento face faces add Kitchen board clock,timer,quote` makes one.

**From the hub, and from chat.** A Zero's screen can be changed from its hub: Devices (or Network)
→ the Zero → *Manage* → **Its screen** shows its faces, and a tap there changes the face on the Pi
at once, over their link. **New face** makes one there too. Only the hub that set the Pi up can do
this.

![Devices on the hub: a Zero's Manage panel, with its screen's faces and the one it wears](screenshots/devices-zero-screen.png)

![Making a face for the Zero from the hub: its name, layout and widgets](screenshots/devices-zero-screen-new.png)

![On a phone: the Zero’s Manage panel with its screen’s faces, full width](screenshots/devices-zero-screen-phone.png)

Or just say it: *"put a clock, a timer and what you last said on my screen"* at the Pi, or *"put the
dashboard on raspberrypi-3"* to your agent on the hub. The agent's `screen_face` tool does it. Said
at a Zero, it changes only that Zero's own screen, whatever is named.

![On the Pi: asked by chat, the screen now wears the Kitchen face with a clock, a timer and its last words](screenshots/kiosk-face-by-chat.png)

### Listening through its hub

A Pi set up from a hub hears through it. What it records is sent to the hub over the link that
set it up, the hub turns it into words with its own whisper.cpp or voice key, and the words come
back. The hub is faster at this than a Pi, and has the keys a Pi set up from it doesn't. If the
hub can't, the Pi uses anything of its own.

So the hub needs a way to hear: Settings → Voice → Listening there (whisper.cpp, or an ElevenLabs,
OpenAI or Google Cloud key). Until it has one, its Devices tab says so. Each machine it sets up is
allowed to use it, as a permission you can revoke in Permissions.

It sends each thing you say once you pause, not word by word. The link adds a few milliseconds;
the wait is the hub's own transcription.

![The hub's Devices tab: it can't understand speech yet, with Set up listening](screenshots/devices-hub-hearing.png)

![The hub saying it cannot hear yet, at phone width](screenshots/devices-hub-hearing-phone.png)

![A hub and a Pi on real servers: speech understood on the hub, every byte checked](screenshots/devices-hub-hearing-terminal.png)

### Typing instead of talking

The band has **⌨ Type**. When nothing on the machine can understand speech, the box is simply
there. Press Enter or **Send**: the answer comes back in the band, like a spoken one, and
nothing opens on the screen. Esc closes the box.

![A Pi's 800x480 kiosk with the box to type to Mr. Pi](screenshots/kiosk-type-box-800x480.png)

![The kiosk after a typed question, the answer in the band](screenshots/kiosk-typed-800x480.png)

![The same kiosk on a 1440x900 screen](screenshots/kiosk-typed-desk.png)

### When it has no network

The kiosk checks the network every 20 seconds. When there's none, the band says **No network**
and shows **Wi-Fi**: the networks in range, strongest first. Tap one, type its password and
**Join**. It joins again on its own at the next start. The password goes to NetworkManager
through a private file that's removed straight away, never on a command line, and nothing keeps a
copy. `bento wifi`, `bento wifi list` and `bento wifi join NAME` do the same from a terminal.
Changing Wi-Fi needs an admin on a machine with accounts.

![A Pi's 800x480 kiosk with no network, offering Wi-Fi](screenshots/kiosk-wifi-offline-800x480.png)

![The networks in range, in the kiosk's band](screenshots/kiosk-wifi-list-800x480.png)

![Typing the password for a network](screenshots/kiosk-wifi-password-800x480.png)

![The kiosk on a 1440x900 screen with no network, typing the password for 1401 in its band](screenshots/kiosk-wifi-password-desk.png)

![The kiosk on a phone-sized screen, typing the password for 1401 under No network](screenshots/kiosk-wifi-password-phone.png)

### A small machine draws its own screen light

A small machine (the lite footprint, which a Pi gets) keeps its own screen light. A phone or a
laptop looking at the Pi draws on its own hardware and keeps the full look.

- **The glass blur starts off.** You can turn it back on in Themes → Effects.
- **Only two scenes are drawn there: Aurora and the Office.** If you chose Office HQ, the Town,
  the World, the Mind, Movement or Crew, that screen shows Aurora instead and keeps your choice
  for when you lift it. Settings → Appearance → Scene offers only those two there and says why.
- **The Office is drawn flat**, and its Design panel says so. The pet sits still, and with
  nothing happening the Office draws once every two seconds.
- **Nothing on the desktop animates forever.** The prompt bar's orb stops breathing and the
  faces stop blinking. Anything that shows work in progress still moves.

To draw everything on that screen anyway, run `bento profile full`.

![Settings on a Pi's own screen offering only Aurora and Office as the scene](screenshots/lite-settings-scene.png)

![The Office drawn flat on a Pi's own screen, with the sentence that says why in its Design panel](screenshots/lite-office-flat.png)

Measured with Chrome drawing in software, as a Pi without GPU drawing has it, at 1280x720 on a
copy of a real company:

| On the Pi's own screen | Before | After |
|---|---|---|
| Aurora (the orb breathing) | 3.6 cores | 0.25 |
| Town, World, Mind | every core | 0.25 |
| Movement, Crew | 2.6 cores | 0.25 |
| Office HQ | 1.3 cores | 0.25 |
| The Office scene (what the kiosk shows) | 1.3 cores | 0.47 |
| The Office app | 0.65 | 0.24 |

The scene rows' Before is the scene alone, with the orb held still. With the orb, each was 3.6 cores or more.

Earlier, at 1920x1080: two windows with the blur took a whole core while nothing happened, and
0.8% without it. The kiosk went from 18% to 4%.

### On a small screen

It fits the screens people put on a Pi: the official 7-inch (800×480), a 3.5-inch (480×320),
1024×600 panels and portrait ones. The Office takes what the band at the bottom leaves, its
rooms side by side on a wide screen. The band is smaller on a short screen, its lines end inside
it, and while there is an answer it gets the room it needs, showing the newest words.

![The kiosk on a 7-inch 800x480 screen, with an answer](screenshots/kiosk-answer-800x480.png)

![The kiosk on a 3.5-inch 480x320 screen, with an answer](screenshots/kiosk-answer-480x320.png)

![The kiosk on a portrait 480x800 screen, with an answer](screenshots/kiosk-answer-480x800.png)

![The kiosk on a 1024x600 screen, waiting](screenshots/kiosk-after-1024x600.png)

Before, a 480-wide screen showed no Office at all, and the band spilled its sentence out of the
card:

![The kiosk at 480x320 before: no Office, the sentence out of its card](screenshots/kiosk-before-480x320.png)

![The kiosk at 480x320 now: the Office, and one short line](screenshots/kiosk-after-480x320.png)

![The kiosk at 800x480 before, with a three-line sentence](screenshots/kiosk-before-800x480.png)

![The kiosk at 800x480 now, with one short line under the Office](screenshots/kiosk-after-800x480.png)

- **Only the screen plugged into the machine** shows the kiosk. A phone or another browser
  looking at the same machine keeps its desktop. To try it anywhere, open the address with
  `#kiosk` on the end.
- **Leave** returns to the desktop until the browser is restarted. Turning the kiosk off for good is
  the switch in Settings, or `bento face kiosk off`.
- **A request from the kiosk is an ordinary chat**, in a thread called *At the screen*, with
  the same permissions as any other. An approval card still appears over the kiosk.
- A browser needs a tap before it may start the microphone and the voice. If it hasn't had
  one, the kiosk says *Tap anywhere to start listening*.

### Open on its screen at start

A Pi set up from your hub can open the kiosk by itself every time it starts, so you plug a
screen in and talk to it. In the hub's *Settings → Network & Teams*, **Install Bento** has two things for
it, and the SD card form has the same two:

- **Open on its screen**, on by default. Bento opens full screen on that machine when it starts.
- **Its agent's name**, like *Chef* in the kitchen or *Fridge*. That's what you call it on its
  screen: *"Chef, what can I make with eggs?"*. The agent's name always wakes it.

![Install Bento with its agent's name and Open on its screen](screenshots/screen-install-form.png)

![Its agent's name and Open on its screen, on a phone](screenshots/screen-install-form-phone.png)

How it opens depends on the machine:

- **Raspberry Pi OS with desktop**: Bento opens full screen when the desktop logs in, which it
  does by itself unless you turned that off.
- **Raspberry Pi OS Lite**, with no desktop: Bento installs `cage` (MIT), a small compositor that
  shows one app full screen, and Chromium, and starts them on the screen at boot. The screen
  shows Bento instead of a login prompt, and no shell is logged in on it: Ctrl+Alt+F2 still asks
  for a password. Without a screen plugged in it waits quietly, and opens when one is.

![A Pi's screen at start: Chef's office, listening](screenshots/screen-kiosk.png)

Either way the microphone is allowed for Bento's own page only, so nobody has to tap a prompt on
a screen with no mouse, and the answer is spoken without a tap first. On a Pi 3 the browser takes
a few hundred megabytes of its memory. To hear you, the Pi needs something that understands
speech: a voice key under *Voice* or whisper.cpp (below).

On the machine itself it's *Settings → Appearance → On this screen → Open at start*, or:

```sh
bento screen status   # whether it opens at start, how, and which screens are plugged in
bento screen on       # shows every change first, then asks
bento screen off      # undoes all of it
```

![Open at start, in Settings](screenshots/screen-settings.png)

![Open at start in Settings, on a phone](screenshots/screen-settings-phone.png)

![bento screen in a terminal, and the hub's install naming its agent](screenshots/screen-terminal.png)

Steps that need root use passwordless `sudo`, or ask for your password at a terminal. With
neither, Bento prints the exact commands left to run.

### Understanding speech

A browser's own speech recogniser sends the audio to Google, and the Chromium on a Raspberry
Pi has no key for that, so it fails on the first word. The kiosk records what you say itself
and this machine turns it into text, with one of:

- **whisper.cpp**, on this machine. Nothing leaves it, and it needs no key. Setup offers to
  install it (*Install whisper.cpp here*): on a Mac through Homebrew, elsewhere built from source
  in your home folder, plus its base model of about 150 MB. Bento also finds one you installed
  yourself in `~/.cache/whisper`, `~/whisper.cpp/models` or `/usr/share/whisper.cpp/models`, or the
  model named in `speech.hear.whisper_model`.
- **A free Groq or Gemini key**, under AI providers. Both give a daily allowance with no card,
  and the key may already be your brain's. Groq runs Whisper and answers in about a second for a
  sentence. Gemini hears the recording sent with a short question; on its free plan Google may use
  what it hears to improve its products. When the day's allowance runs out, the kiosk says so.
- **The voice service under Settings → Voice.** The key that gives your agents their voices also
  hears you: ElevenLabs (Scribe), OpenAI (or the key under AI providers) or Google Cloud (its project
  needs the Speech-to-Text API turned on). Each costs a little per minute of audio.
- **This browser**, where its own recogniser works.

**Auto** uses whisper.cpp when it is here, then the service you chose for speaking, then a free
Groq or Gemini key, then any other key that can hear. You choose it in *Settings → Voice →
Listening*. With none of them, Settings and the setup step show one key box (Groq and Gemini first,
checked before they're saved, and your brain left as it is) and *Install whisper.cpp here*. The kiosk
shows the sentence that says what to add, and no microphone.

An agent app such as Claude Code, Codex or Antigravity CLI can't turn a recording into words for Bento.
When one is your brain and nothing else can hear, the sentence says so.

It's an utterance at a time: the kiosk records until you pause, then sends that. Words don't stream
in while you're still talking.

![Settings, Voice, Listening on a machine that can't hear yet: one key box with Groq and Gemini first](screenshots/hear-free-key-desk.png)

![After a Groq key is added: Speech is understood by Groq, with the key under AI providers](screenshots/hear-free-key-after-desk.png)

![With an ElevenLabs key under Voice, the kiosk hears with it](screenshots/kiosk-hears-with-voice.png)

![Setup, on a machine that can't hear yet: a voice key or whisper.cpp](screenshots/onboarding-voice-fix.png)

![With nothing that can understand speech](screenshots/kiosk-deaf.png)

### When Bento is the whole session

In the session mode, the screen is drawn by WebKitGTK. It used to refuse every microphone
request, because nothing answered WebKit's permission question, so voice input never
worked there. The session host now grants the microphone, and only the microphone, to this
machine's own page.

## In a terminal

```sh
bento face                      # what is on, and what can understand speech
bento face buddy on|off|auto
bento face kiosk on|off
bento face wake name|always
bento face word Hey Bento             # a wake word of your own; the name still works
bento face test                       # record, understand, check the wake word
bento face hear auto|whisper.cpp|groq|gemini|elevenlabs|openai|google|browser
```

A terminal has no office to draw, so here you only set it.

## Only your voice wakes it

Each person can record a voice print, so the screen ignores the wake word from voices it does
not know. Setup offers it in the voice step, right after the wake word works. Later it is under
Settings → Voice → Listening.

![Your voice print in Settings: three recordings saved, and the switch that makes only your voice wake the screen](screenshots/voice-print.png)

Say the wake word in a short sentence three times ("Bento, good morning."). Each recording is
turned into numbers on this machine and then thrown away. A recording that does not sound like
the earlier ones is refused, so somebody else speaking does not become part of your print. After
the third, **Only my voice wakes this screen** is on; untick it to let any voice wake it again.

![Your voice print on a phone, with the buttons at tap size](screenshots/voice-print-phone.png)

What it is:

- A filter. It never signs anybody in, never switches account and never approves anything. A
  recording of your voice could pass it, so everything an agent does is still asked as before.
- Yours. The print is a file in your own home on this machine, readable only by you. No screen,
  command or agent can read the numbers back. **Delete my voice print** removes it.
- For whoever is signed in. On a machine with accounts each person records their own, signed
  in, and the screen filters for the person signed in on it.

It needs a speaker model on the machine first: a speech library and a 28 MB model, about 70 MB
together, Apache-2.0, installed in your home folder when you say yes. Nothing is sent anywhere.

![Before the model is installed: one line and the install button](screenshots/voice-print-install.png)

Limits to know: a recording shorter than about a second cannot be judged, and the screen says
"say a little more" instead of guessing. It was measured on recordings of three speakers (the
same voice scored 0.67 to 0.91, different voices at most 0.46, the line is 0.55); it has not
been measured on a Raspberry Pi's microphone across a room. While the filter is on the model
stays loaded and uses about 100 MB of memory.

From a terminal, on a machine without accounts:

```
bento face print                              # what is saved
bento face print install                      # the speaker model
bento face print record                       # three recordings from the microphone
bento face print record a.wav b.wav c.wav     # or from files
bento face print only off                     # any voice wakes it
bento face print forget                       # delete it
```

## The agent's name

A new machine's agent is called Bento. Change it in Settings → Agents, or in the Setup app under
**Name your agent**. A machine set up before this, whose agent was Aria, keeps Aria. The agent's name is
always a wake word.

