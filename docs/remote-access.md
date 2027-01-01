# Remote access

Reach your Bento desktop from your phone, a tablet, or another machine — the whole desktop, laid
out for whatever screen you opened it on.

It is **off until you turn it on**, and it will not turn on without a lock: an account, or a
passphrase on a machine with no accounts. Bento gives whoever is looking at it a real shell on your machine, so
serving it to the network is the same decision as handing someone your terminal.

---

## Turning it on

**In the desktop:** **System Settings → Remote access** → *Turn remote access
on*. On a machine with no accounts, set a passphrase there first. The panel then shows the addresses your
machine is reachable at.

**Headless** (a Pi, a server, anything you only reach over SSH):

```bash
bento remote --on --passphrase 'a long passphrase you will remember'
bento remote                       # show the current state and addresses
bento remote --off                 # back to loopback only
```

Restart Bento afterwards — the bind address is chosen when the server starts.

### A passphrase, or an account — not both

**A passphrase is not a user.** On a machine with no accounts there is nobody to be:
you sign in with one shared secret and you are the machine itself, which is the right
shape for one person and one Pi. That is why the sign-in page asks for a passphrase
and no username.

If you would rather sign in *as somebody*, add an account:

```bash
bento user add ada               # the first account is an admin, whatever you ask for
bento remote --on --bind 0.0.0.0 # no passphrase needed — the account IS the lock
```

Three things follow, and they are the whole reason this is a choice rather than an
extra step:

- **Accounts win.** Once one exists, `remote.lock_kind` reports `accounts` and the
  passphrase becomes config nothing reads. `bento remote --passphrase …` on such a
  machine says so rather than storing a second secret — a door only some people have
  the key to is a door that gets propped open.
- **Everything already here becomes the first account's** — the database, the soul,
  the assets, the linked phone. Adding a user must not look like a fresh install to
  the person who was already using the machine.
- **The keyboard stops being an identity.** A machine with accounts asks who you are
  locally too, because "whoever is sitting here" cannot be a login once there is more
  than one person. The phone in your pocket then signs in with the same username and
  password as the desktop.

`bento remote` states which of the two is in force, and who.

---

## Using it from your phone

1. Open the address the settings panel shows, e.g. `http://192.168.1.24:8321`.
2. Sign in — with the passphrase, or with your username and password if this machine
   has accounts. The device stays signed in for 30 days.
3. Put it on your home screen. Home and More both carry a card for it. On Android it's one
   **Install** button. On an iPhone the card shows the two taps: *Share → Add to Home Screen*.

Installed, Bento opens full screen from its own icon, with its own place in the app switcher.
On Android, press and hold the icon for shortcuts to Chat, the Brief and Apps. On a phone Bento has a layout
of its own, with tabs at the bottom and one app on screen at a time. See
[The phone layout](desktop.md#the-phone-layout).

**A secure address gives the full install.** A phone's browser only installs a site as an app
over HTTPS. Tailscale's address, a Cloudflare tunnel or your own certificate all count. On a
plain `http://192.168…` address the phone adds Bento as a shortcut, which still opens full
screen on an iPhone, and the card says which one you're getting.

**When your Bento can't be reached**, an installed Bento says so on a screen of its own, with
what to check, and opens by itself when the machine answers again. That screen is the only thing
kept on the phone. No page, chat or file of yours is stored there.

<img src="screenshots/phone-layout-offline.png" alt="An installed Bento on a phone when the machine can't be reached: what to check, a Try again button, and a line that it keeps trying" width="300">

### Notifications on your phone

Bento can tell your phone or another browser when something needs you and no page of it is open in
front of you. Turn it on from the device itself: **More** on a phone, or **Settings → Channels →
Phones and browsers**, then **Turn on**. **Send a test** shows you one.

<img src="screenshots/push-phone.png" alt="Settings, Channels, Notifications on a phone: on for this device, Send a test, and the list of your devices" width="300">

What each device hears about is yours to tick:

| Kind | When |
|---|---|
| Steps that need your yes | An agent, a mission or an app is waiting for you. |
| Things in your Brief that need you | A mission filed something that needs you or a decision. |
| Today's step for a goal | Once a day, after eight in the morning. |
| Long work that finished | An app, a project step, a mission, or a chat answer that took over a minute. |
| Security | A sign-in from a new place, or something Bento stopped. |

**What it needs.** A page over https: browsers don't allow notifications on a plain
`http://192.168…` address. Tailscale, a Cloudflare tunnel or your own certificate all give you one.
On an iPhone or iPad, add Bento to the Home Screen first and turn notifications on in there. That
needs iOS 16.4 or newer. The card says which of these is missing.

**What the lock screen shows.** Who asks and what kind of step, in Bento's words: "Your agent wants
to run a command on this machine." It never shows the command, a file, a title from your Brief or
what an agent wrote. Tap it and the page opens at the approval, the goal, the app or the chat.

**When it stays quiet.** Nothing is sent while a Bento page of yours is in front of you, on any
device. A sign-in from a new place is the exception. Between ten at night and eight in the morning
only approvals, security and work you started yourself come through. An hour holds 30 notices at most, and a newer one
about the same thing takes the last one's place. When you answer an approval somewhere else, the phone's
notice changes to say it's answered.

**Who carries it.** Your browser's own push service: Google's, Apple's, Mozilla's or Microsoft's.
Each notice is encrypted for that one browser, so the service sees when one was sent and roughly
how big it is, and none of the words. Your devices are kept in your own account. **Remove** takes
one off, signing out on a device stops it there, and signing out everywhere stops them all.

In a terminal:

```
bento notify devices          # what hears from Bento, and when it last did
bento notify test iphone      # send one
bento notify off iphone       # stop one (or all of them, with no name)
```

The machine's own screen can't take these. Telegram and WhatsApp hear the same news when you've set those up,
[each kind switched on or off there](integrations.md#what-bento-tells-you-and-where).

### A page that needs your password

When your agent meets a sign-in page during a Telegram or WhatsApp chat, it can send you a link
that opens that one page here, after you sign in as above. It only works while remote access is
on. See [Signing in from the phone you're holding](live-windows.md#signing-in-from-the-phone-youre-holding).

---

## What travels, and what doesn't

This is the one thing worth understanding before you use it from a phone, because
it explains a result that otherwise looks like a bug.

There are **two different things** on the host machine:

| | Where it lives | Does it reach your phone? |
|---|---|---|
| The Bento **shell** — windows, dock, deck, apps, chat | an HTML page served over HTTP | **Yes.** This is what remote access sends |
| **Native apps** — LibreOffice, a browser, a terminal | windows the compositor paints on the host's physical display | **No.** They were never in the page |

So launching a system app from your phone really does start it — **on the machine
at home**, on that machine's monitor. Your phone gets the taskbar entry, because
the compositor tells the server and the server tells the page. It does not get the
pixels, because those pixels are on a screen in another room.

Bento says so now rather than looking broken: a launch from a remote client
answers with *"opened on <host>"* and an explanation, not a bare tick.

**What you can still do from anywhere:** every window verb goes through the
compositor, so native windows can be focused, moved between desktops, minimised,
maximised and closed from the taskbar and the Window menu, remotely, exactly as
if you were sitting there.

**To see them: the Host Screen app.** It fetches a frame of the machine's real
display (`grim`, which the session already ships for screenshots) and refreshes
it. That is a picture, not a video, and you cannot click on it — but it answers
"did it open, and what is it showing", which is usually the question.

### Actually using a native app: Remote Desktop

![Bento's Remote Desktop open in a phone browser, showing the machine's real screen with a native app on it and a toolbar of keys a phone keyboard lacks](screenshots/phone-remote-desktop.png)


Seeing is not using. To click and type inside a native app you need pixels streamed *and* input
sent back. Bento does that **through its own authenticated connection**, which is what makes it
safe and what makes it work from a phone with nothing installed on the phone:

```
phone browser ──HTTP──> Bento ──loopback──> wayvnc ──> the real screen
               passphrase +      127.0.0.1:5900
               signed session
```

Turn it on at the machine (**Host Screen → Take control → Start**, or the **Remote Desktop** app),
then open `/remote-desktop` on the phone — you are already signed in. The client is
[noVNC](https://novnc.com) (MPL-2.0), a distribution package Bento serves rather than bundles;
install it from **System Settings → Components** if it is missing.

The VNC port **never leaves `127.0.0.1`**, exactly as before. That is the whole point: wayvnc has no
password of its own, so instead of exposing it, Bento is the thing you authenticate to — the same
passphrase, PBKDF2, signed cookie and backoff as the rest of this page. Nothing new is opened to the
network; the client just moved into the browser.

The page is built for a thumb: a toolbar for the keys a phone keyboard has no room for (Esc, Tab,
latching Ctrl/Alt/Super, arrows, Ctrl+Alt+Del), *Fit* versus *1:1 and pan*, and safe-area insets so
it works added to the home screen.

### A native VNC client instead: Take control

Seeing is not using. To click and type inside a native app you need pixels
streamed *and* input sent back — remote-desktop work, which
[`wayvnc`](https://github.com/any1/wayvnc) (ISC) does properly for wlroots. So
Bento starts it rather than reinventing it: **Host Screen → Take control**
offers *Install wayvnc…* if it is missing, then Start/Stop, and shows the address.

**It binds `127.0.0.1` only, always.** wayvnc ships with security type "None" — no
password — so putting it on the network would hand the whole machine to anyone
who can reach port 5900, undoing every other lock here. Bento will not do that
on your behalf. Reach it the way you reach anything else on that machine:

```bash
ssh -L 5900:127.0.0.1:5900 you@your-machine     # then point a VNC client at localhost:5900
```

or over the VPN you already use (Tailscale/WireGuard). The panel shows the exact
tunnel command with a copy button. If you want it exposed directly, configure
wayvnc's own authentication and run it yourself — that is a deliberate choice,
not a checkbox here.

It stops when you stop it, and when Bento shuts down — an orphaned VNC server
is an unauthenticated door left open.

| | Host Screen | Remote Desktop | A native VNC client |
|---|---|---|---|
| See the host display | a refreshing still | yes, live | yes, live |
| Click and type in native apps | no | **yes** | yes |
| Works from a phone | yes | **yes, in the browser** | only with a VNC app |
| Needs installing on the machine | no | wayvnc + novnc, one click each | wayvnc |
| Needs installing on the phone | no | **nothing** | a VNC client |
| How it is protected | Bento's passphrase | **Bento's passphrase** | your SSH tunnel or VPN |
| VNC port exposed | n/a | no — loopback only | no — loopback only |

---

## What the lock actually does

| | |
|---|---|
| **Off by default** | `remote.enabled` starts false, and `enabled` without a passphrase is not a reachable state — the config is re-checked on every load, so hand-editing `config.json` cannot open it. |
| **Refuses to bind** | `bento serve --host 0.0.0.0` exits with an error unless remote access is properly on. The flag alone is not consent. |
| **Loopback is trusted, for a person** | Using Bento on the machine it runs on is unchanged, signed in or not. The kernel decides the source address, so a LAN client cannot forge it. A request naming a host this machine doesn't answer to, one carrying a proxy's headers, and a process Bento started are not given that trust, as below. |
| **Everything else needs a session** | Passphrase → PBKDF2-SHA256 (210k rounds) → an HMAC-signed cookie. The passphrase itself is never stored. |
| **Websockets too** | `/ws` and `/ws/terminal` are gated by hand, because they bypass HTTP middleware — and the terminal one is literally a shell. |
| **Backoff** | Five wrong guesses from one address and it starts waiting, doubling up to an hour. Every attempt is written to the Logs app. |
| **Only from the machine** | `POST /api/remote` is refused unless it comes from somebody at this machine who is its admin. An agent, an app, a process Bento started, or someone already signed in remotely cannot widen access. |
| **Nothing cached** | The desktop shell and the lock screen are the same URL with different answers, so both are `no-store` — a browser can never serve one in place of the other. |
| **Changing the passphrase signs everyone out** | Sessions are signed with the passphrase hash. |

---

## What it is not

With a passphrase it is **one shared secret protecting one machine**: everyone who has it is the same person to Bento.
**Sign out every device** ends all of its sessions, and changing the passphrase does too. With accounts, each person
signs in as themselves and sees their own desktop. [Users](users.md) has what each of them can do.

It also speaks **plain HTTP**. On your own network that is a reasonable trade; on the open internet
it is not — the passphrase would cross the wire in the clear, and so would everything else.

**Do not port-forward Bento to the internet.** If you want it from outside your home:

- **Tailscale / WireGuard** — the machine joins your private network and nothing is exposed
  publicly. This is the recommended answer, and it needs no changes here.
- **A reverse proxy you trust** (Caddy, nginx, Cloudflare Tunnel) terminating TLS and adding its
  own authentication in front. Keep the Bento passphrase on as well — defence in depth.

### Which names it answers to

A web page can point its own name at 127.0.0.1 (DNS rebinding), and then its requests look local and
same-origin. So Bento only answers to names it knows, and refuses the rest with a 421 saying what to do:

- any IP address, `localhost`, and this machine's own name, including `<name>.local`, `.lan` and `.home`
- Tailscale names (`.ts.net`), a live cloudflared tunnel, and Render's and Fly's names for the service
- what you add: `bento remote --allow-host bento.example.com`, or System Settings → Remote access
- on a host with no shell, `AGENTOS_ALLOWED_HOSTS=bento.example.com,*.example.org` in its environment.
  `*` switches the check off, which puts this hole back on any machine that trusts loopback.

Webhooks, the run bridge, the standby door and sign-in callbacks are not name-checked: each has its own secret.

### Behind a proxy

Bento never treats a request as local when it carries a proxy's headers (`X-Forwarded-For`, `Forwarded`,
`X-Real-IP` and friends), and uvicorn is pinned not to rewrite the client address from them. Tailscale,
cloudflared, Caddy and a normal nginx setup all send them.

A forward that adds no header (`ssh -R`, socat, frp, an nginx `proxy_pass` with no `proxy_set_header`)
arrives as an ordinary loopback connection, and nothing on this machine can tell. If you run one of those
to reach this machine from elsewhere, set `remote.trust_loopback` to false, so loopback needs a sign-in too.

### Loopback is trusted, and only for a person

On a machine with no accounts, a loopback connection with no cookie is the person at the machine, unless
it comes from a process Bento started: an agent's shell, a forwarded CLI, an MCP server, the agent's
browser, or a command in Bento's own Terminal. Those are refused on every route and socket, and the attempt
is on the security record (`bento security`). The agent's jail keeps its network, because agents need curl,
pip and git, so this check is what stops jailed code using your authority. It also refuses another Unix
user's process. Tokens still work: the run bridge, apps and webhooks each carry their own.

So in Bento's own Terminal, `bento` verbs that talk to the server say they can't act as you. Those verbs
work in a terminal outside Bento, and verbs that read the files directly work anywhere. A browser Bento
opens for you comes with a one-time ticket, which it swaps for a session cookie.

This check reads Linux's `/proc`. **On macOS and Windows there is no answer, and loopback stays trusted**,
so a process started by the agent there can still use your access. Use accounts on such a machine. It also
cannot see a process somebody else starts on request: unjailed code that asks `systemd-run`, cron or ssh to
localhost to run something has left the tree, and it could edit Bento's files anyway. The jail takes away
the session bus for that reason.

### Locking

Lock covers the browser it was pressed in. On a machine with no accounts, it also stops loopback trust
until somebody unlocks with the passphrase, so a private window can't walk round it, and `bento` verbs that
talk to the server say it is locked until then. Open sockets close when you lock, sign out or lose the
account, and a cookie copied before a lock or sign-out stops working. A password or role change, or
`bento user signout <name>`, signs that account out on every device.

---

## Turning it off

```bash
bento remote --off
```

or the same switch in System Settings. Everything from the network is refused immediately, sessions included,
and anything publishing this machine is stopped (a cloudflared quick tunnel, and `tailscale serve` if it
publishes this port). The socket itself stays bound until the next restart, and the answer says so.
