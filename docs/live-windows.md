# Live windows: your browser, your terminal and your apps, shared with your agent

Some windows on the Bento desktop are not pages. They show a real process running on
this machine, and you and your agent both use it, at the same time if you like:

- **Web** is a real Chromium, signed in where you signed in. Your agent reads and clicks
  in the same tabs you see.
- **Terminal** sessions keep running when you close the window. Your agent can read one
  and type into it.
- **An installed app in a window** (an editor, a file manager, xterm) runs on this
  machine and is drawn inside a Bento window, so you can use it from a phone too.

## The browser, and the part only you can do

Ask your agent about something behind a sign-in ("what's the status of my last order?")
and it opens the site in the shared browser. When the page wants a password, a code from
your phone or a CAPTCHA, the agent stops. The Web window pulses, a toast says what it needs,
and a bar across the page says it in the agent's words.

![The shared browser asking you to sign in, with the agent's note above the page](screenshots/live-browser-needs-you.png)

Chat shows the same wait under the agent's message, with a button that opens the browser for you.

![Chat while the agent waits for you to sign in to Instagram, with Open the browser](screenshots/chat-browser-wait.png)

<img src="screenshots/chat-browser-wait-phone.png" alt="The same waiting card in Chat on a 390px phone, with Open the browser" width="300">

You sign in in that window, as you would in any browser. Type the code when it asks.

![The verification code page, in the same window, still waiting for you](screenshots/live-browser-code.png)

The agent notices when the sign-in page has gone, or you press **Done, carry on**. It then
reads the page in the same tab, with your session, and answers.

![The agent's answer in Chat, read from the orders page after you signed in](screenshots/live-browser-answer.png)

Google is the one site this doesn't work for: it refuses to sign in to a browser a program drives,
and the Web window says it is one. When that happens the Web window offers **Open a normal window**,
which opens the same browser as an ordinary window on this computer for you to sign in. See
[Websites → Google sign-in](sites.md#google-sign-in-a-normal-window).

### When you're on your phone

If you asked from Telegram or WhatsApp, the agent asks you there. It sends a picture of the
page and what it wants. For a code, reply with the code: the agent types it into the code
field, submits it, and carries on in the same session. The Web window shows "Typing the code
from your phone", never the digits.

![What the phone gets: the code page, cropped so the field is readable](screenshots/live-browser-phone-photo.png)

![The whole exchange on Telegram: the question, the page, the code, the answer](screenshots/live-browser-phone-chat.png)

A mission that meets a sign-in page while nobody has the desktop open asks your phone the same
way. Sites you stay signed in to, and what asks you before a post goes out, are in
[Websites you're signed in to](sites.md).

*The chat above is redrawn from the messages the bot sent in a test run against a stand-in for Telegram.*

- **The code is never kept.** A reply that answers the page goes into the page and nowhere
  else: it is not saved in the conversation, not written to the log, and not seen by the model.
- **Only the chat that was asked can answer.** The wall is asked of the chat whose turn met
  it, while that turn runs. A message from anyone else, or anything that isn't a code,
  goes to the agent as usual.
- **A password is never taken from a chat.** Chat history would keep it. For a password or a
  CAPTCHA you can open the page on the phone itself (next section), or sign in on a screen
  and tap **Done, carry on** (on WhatsApp, reply "done").

### Signing in from the phone you're holding

For a password or a CAPTCHA the message has a second button, **Open on this phone** (on
WhatsApp, reply "open"). It sends you a link into your Bento's remote access. You sign in
there first, then that one page opens in your phone's browser, and what you type goes
straight into the real page.

This needs [remote access](remote-access.md) to be on. With it off nothing is offered, and
the message says so.

![The whole exchange on Telegram: the offer, the link, and the agent carrying on](screenshots/handoff-telegram.png)

*Redrawn from the messages the bot sent in a test run against a stand-in for Telegram.*

1. Tap **Open on this phone**. The message says what that does before you tap.
2. Open the link. Your Bento's sign-in page appears: the remote passphrase, or your
   username and password on a machine with accounts. A phone that is already signed in
   skips this.
3. The page appears. Sign in on it, including any code it asks for next.
4. When the site lets you in, the link closes by itself and the agent carries on. You can
   also tap **Done**.

![The link opens your Bento's own sign-in page first](screenshots/handoff-phone-signin.png)
![The real sign-in page on the phone, with a password typed](screenshots/handoff-phone-page.png)
![Somebody with only the link stays on the sign-in page](screenshots/handoff-phone-stranger.png)

How it is kept safe:

- **Only through remote access.** There is no second way in. The link is an address inside
  your Bento's remote access, behind the same sign-in, back-off and locked screen as the
  rest of it. Somebody who only has the link sees the sign-in page and nothing of the page.
- **Only you.** On a machine with accounts, the link opens only for the account the page is
  waiting for. Another account is refused, and that is written in the ledger.
- **Only you can ask for it.** No agent can open a link: there is no tool for it. Your tap
  in your own chat is the permission, and it is written in the ledger.
- **Only that page.** The phone can tap and type on the page at the wall. It has no address
  bar and can't reach the browser's other tabs.
- **Only for that long.** The link has to be opened within 5 minutes and lasts 15 at most.
  It ends when you finish, when the site lets you in, when you say "close", or when remote
  access is switched off.
- **It says how the connection is protected.** Over HTTPS or Tailscale it is encrypted. On
  the same Wi-Fi with neither, it isn't encrypted beyond your Wi-Fi's own lock, and both the
  chat and the page say so. Use Tailscale or HTTPS if you sign in away from home.
- **Nothing is kept.** The password goes into the page. The link is never written to the log.

On the desktop, the Web window says the page is open on your phone and has **Close it**.
System Settings → Remote access has the switch (**Sign-in links for your phone**), which only the
machine's admin can change, at the machine. In a terminal, `bento handoff` shows whether
links are offered and what is open, `bento handoff close` closes it, and
`bento handoff on|off` is the switch.

![The Web window while a link is out, with Close it](screenshots/handoff-web-window.png)
![The switch in System Settings → Remote access](screenshots/handoff-settings.png)

Things to know:

- **Only web pages.** The browser opens http and https and nothing else, so a page cannot
  be used to read `file:` paths or browser settings.
- **Clicks and typing are asked for per site.** Reading a page is safe. Clicking,
  typing or pressing a key on a site is `browser.act` on `site:<host>`, so a grant can be
  for one shop and not your bank. An agent's hands (Settings → Executors) can be limited
  to a list of web addresses, and the browser keeps to it.
- **Untrusted words don't spend your session somewhere else.** Anything the agent read
  marks the turn. A click on the same site as everything it read is allowed. Once it has
  read anything else (another site, a mail, a fetched page), the next click asks you.
- **Nobody here, nobody waits.** If no screen has Bento open and you didn't ask from your
  phone, the agent stops and tells you what is needed instead of waiting.
- The browser keeps its own profile in your home (`browser/profile`), apart from any
  browser you use yourself. It closes after 20 idle minutes and opens again on use.
- **It doesn't offer to save passwords.** Sign-ins last as cookies. The browser's own
  password and autofill pop-ups are off, because a pop-up can't be shown in a window like
  this one.
- A tab is named by its page. It used to show the address.

## Bento's own browser

The Web window, [recordings](recordings.md), the Stage's pictures and files, app screenshots and
printed pages all need a Chromium-family browser. A server, a container or a fresh machine often
has none, and Ubuntu's `chromium` is a snap that can't keep its profile where Bento keeps yours.
So Chromium comes with Bento.

- **The installer downloads it** as one of its steps. `--no-browser` leaves it out.
- **The cloud image is built with it.**
- **An install that has none gets it at its next start**, in the background. This is how a
  machine that updated into this version gets it. Settings → System → Browser has the switch,
  and so does `bento browser auto off`.

If that download didn't happen (no network at the time, or you switched it off), the Web window
offers it:

![The Web window on a machine with no browser, offering to download Bento's own](screenshots/own-browser-offer-desk.png)

Press **Download Bento's browser** and it is fetched, checked and used. The Web window opens by
itself when it's ready.

![The Web window showing a page with the browser Bento just downloaded](screenshots/own-browser-web-desk.png)

- **What it is.** Google's Chrome for Testing build of Chromium, about 170 MB, downloaded by
  your machine from Google. Chromium's source is open (BSD-3-Clause and others); the build is
  Google's and comes under Google's terms. It isn't in Bento's repository.
- **Where it goes.** `~/.local/share/bento/browser`, in your own user folder. No admin password.
  Every account on the machine uses the same copy; each account's sign-ins stay in its own
  sealed profile, as before.
- **Which browser Bento uses.** Its own. Until it has one it uses Chrome, Chromium, Edge or
  Brave if one is installed. Settings → System → Browser says which.
- **A new build is tried before it replaces the old one.** One that won't start is thrown
  away and the working one stays.
- **It tells you when it's old.** After 45 days Settings and `bento doctor` offer the update.
  A browser that holds your sign-ins should be current.
- **On a bare server it may need a few system libraries.** Bento reads which are missing
  and prints the one command that installs them (that one needs `sudo`). **Check again** when
  you've run it.
- **Only an admin changes it**, and no agent can install, update or remove it.

![Settings → System → Browser, with Update it and Remove](screenshots/own-browser-settings-desk.png)

On a phone the same card is in the Web app:

![The Web app on a 390px phone, offering to download Bento's own browser](screenshots/own-browser-offer-phone.png)

From a terminal:

```bash
bento browser            # which browser Bento uses, and whether it runs
bento browser install    # download Bento's own
bento browser update     # get the newest build
bento browser check      # does it start, and what is missing if not
bento browser remove     # go back to the machine's browser
bento browser auto off   # don't fetch it at a start
```

**Where it can't.** There is no such build for Linux on ARM, so a Raspberry Pi uses the system's
`chromium` package (`sudo apt install chromium`), and Bento says so. Windows isn't driven yet.

**In the cloud image.** The image is built with it, and the build fails if the browser can't
start there. `docker build --build-arg BROWSER=0 .` leaves it out. An image with the browser
holds Google's build, so whoever publishes that image is passing it on under Google's terms.
The browser only uses memory while a page is open; give a machine that uses it 1 GB.

**Tested.** Everything above was run on a real server against a stand-in for Google's download
(`packaging/dev/own-browser/run.py`): offer, download, the Web window opening a page, update,
remove, a build that won't start, the phone, and a start that fetches it unasked. The download
from Google itself and the macOS build have not been run yet. The image with the browser is built
and its browser started by the project's own build check.

## When the browser won't start

The Web window says why, in Chromium's own words turned into a sentence: a missing system library, another Chromium using Bento's profile, or the most common one on Ubuntu 23.10 and newer, AppArmor blocking Chromium's sandbox for a program it has no rule for. Bento's own browser has none until you add one. **Let Bento's browser run** (in the Web window, or Settings → System → Browser) writes that one rule, the same kind Ubuntu ships for Chrome, and asks for your password to do it. `bento browser allow` does the same from a terminal.

![The Web window saying AppArmor stops Chromium's sandbox, with a Let Bento's browser run button](screenshots/browser-start-apparmor-desk.png)

## Terminal sessions that stay

Close the Terminal window and the shell keeps running. Open the Terminal again and you
are back in the same session, with what it printed while you were away. The window's
menu lists every session and starts new ones.

Your agent can read a session (`terminal_read`) and type into one (`terminal_send`), and
a line of its own shows in the window when it does. A line it types is judged like a
command: it only reads, or it asks you. If something other than the shell has the
keyboard (an editor, ssh, a `[y/N]` prompt), typing into it always asks you, at every
autonomy level, and the card says what is running.

![The agent asking before it types into a terminal where sleep is running](screenshots/live-terminal-ask.png)

From another computer, `bento terminal attach` joins the same session over SSH:

```
bento terminal                 # list sessions and what each is running
bento terminal attach          # the newest one (or an id, a name, or "new")
bento terminal end t1a2b3      # end one
```

Ctrl+] leaves the session running.

## An installed app in a window

In the Apps launcher, tick **In a window** and open an app. It starts on this machine in
its own invisible display and is drawn in a Bento window you can click and type in.
Without the tick it opens on this machine's own screen, as before. From a phone or
another computer an app always opens in a window when it can, because that is the only
way to see it there.

![xterm running on this machine, drawn and typed into inside a Bento window](screenshots/live-app-window.png)

Your agent can list and open them too (`app_windows`, `app_window_open`), look at one
(`app_window_look`) and click or type in it (`app_window_act`). Opening and acting ask.

It needs Linux and either:

- **X11:** `Xvfb`, `xdotool` and `ffmpeg` (offered as *Native apps in a window* and
  *ffmpeg* in the installer), or
- **Wayland:** `sway`, `grim` and `wtype`.

Where neither is there, the launcher says what to install in place of the checkbox. Each app gets a
display of its own, so it never appears on your own screen. waypipe and PipeWire are not
used: waypipe needs a compositor on this side anyway, and PipeWire screen capture asks
you to pick a window every time.

## The three faces

- **Desktop (GUI):** the Web window, the Terminal and its Sessions menu, the launcher's
  *In a window*. All of it works from a phone: the stream fits the window, a tap is a
  click, and the keyboard button opens the phone's keyboard.
- **Terminal (TUI):** `bento terminal attach` is the same session. `bento windows` lists
  the browser's tabs (and whether it needs you), terminal sessions and app windows. A web
  page or an app is a picture, so a terminal lists them and says to open them on a
  screen. On a machine with no screen at all, Telegram or WhatsApp is where a code page
  reaches you.
- **Session (SUI):** the same windows. When the browser needs you, the desktop also comes
  to the front, above native windows.

## For an agent on Claude Code, Antigravity CLI or Codex

A chat forwarded to an agent CLI gets these tools through the same door as its team
(`mcp__bento__browser_open` and the rest), each call through this OS's permissions. Its
own web fetch sees the anonymous web. For a site you are signed in to, it uses yours.
