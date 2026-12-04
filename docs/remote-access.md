# Remote access

Reach your AgentOS desktop from your phone, a tablet, or another machine — the whole desktop, laid
out for whatever screen you opened it on.

It is **off until you turn it on**, and it will not turn on without a passphrase. That is not
caution for its own sake: AgentOS gives whoever is looking at it a real shell on your machine, so
serving it to the network is the same decision as handing someone your terminal.

---

## Turning it on

**In the desktop:** **System Settings → Remote access** → set a passphrase → *Turn remote access
on*. The panel then shows the addresses your machine is reachable at.

**Headless** (a Pi, a server, anything you only reach over SSH):

```bash
agentos remote --on --passphrase 'a long passphrase you will remember'
agentos remote                       # show the current state and addresses
agentos remote --off                 # back to loopback only
```

Restart AgentOS afterwards — the bind address is chosen when the server starts.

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
3. **iOS:** *Share → Add to Home Screen*. **Android:** *⋮ → Install app*.

That last step is what makes it feel like a client rather than a tab: the app launches full-screen
with no browser chrome, its own icon, and its own place in the app switcher. The desktop already
knows it is on a phone — windows open as full-bleed sheets, the dock spans the bottom edge, and
the launcher and popovers become sheets. See [Phone, tablet, desktop](desktop.md#phone-tablet-desktop).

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
| The AgentOS **shell** — windows, dock, deck, apps, chat | an HTML page served over HTTP | **Yes.** This is what remote access sends |
| **Native apps** — LibreOffice, a browser, a terminal | windows the compositor paints on the host's physical display | **No.** They were never in the page |

So launching a system app from your phone really does start it — **on the machine
at home**, on that machine's monitor. Your phone gets the taskbar entry, because
the compositor tells the server and the server tells the page. It does not get the
pixels, because those pixels are on a screen in another room.

AgentOS says so now rather than looking broken: a launch from a remote client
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
sent back. AgentOS does that **through its own authenticated connection**, which is what makes it
safe and what makes it work from a phone with nothing installed on the phone:

```
phone browser ──HTTP──> AgentOS ──loopback──> wayvnc ──> the real screen
               passphrase +      127.0.0.1:5900
               signed session
```

Turn it on at the machine (**Host Screen → Take control → Start**, or the **Remote Desktop** app),
then open `/remote-desktop` on the phone — you are already signed in. The client is
[noVNC](https://novnc.com) (MPL-2.0), a distribution package AgentOS serves rather than bundles;
install it from **System Settings → Components** if it is missing.

The VNC port **never leaves `127.0.0.1`**, exactly as before. That is the whole point: wayvnc has no
password of its own, so instead of exposing it, AgentOS is the thing you authenticate to — the same
passphrase, PBKDF2, signed cookie and backoff as the rest of this page. Nothing new is opened to the
network; the client just moved into the browser.

The page is built for a thumb: a toolbar for the keys a phone keyboard has no room for (Esc, Tab,
latching Ctrl/Alt/Super, arrows, Ctrl+Alt+Del), *Fit* versus *1:1 and pan*, and safe-area insets so
it works added to the home screen.

### A native VNC client instead: Take control

Seeing is not using. To click and type inside a native app you need pixels
streamed *and* input sent back — remote-desktop work, which
[`wayvnc`](https://github.com/any1/wayvnc) (ISC) does properly for wlroots. So
AgentOS starts it rather than reinventing it: **Host Screen → Take control**
offers *Install wayvnc…* if it is missing, then Start/Stop, and shows the address.

**It binds `127.0.0.1` only, always.** wayvnc ships with security type "None" — no
password — so putting it on the network would hand the whole machine to anyone
who can reach port 5900, undoing every other lock here. AgentOS will not do that
on your behalf. Reach it the way you reach anything else on that machine:

```bash
ssh -L 5900:127.0.0.1:5900 you@your-machine     # then point a VNC client at localhost:5900
```

or over the VPN you already use (Tailscale/WireGuard). The panel shows the exact
tunnel command with a copy button. If you want it exposed directly, configure
wayvnc's own authentication and run it yourself — that is a deliberate choice,
not a checkbox here.

It stops when you stop it, and when AgentOS shuts down — an orphaned VNC server
is an unauthenticated door left open.

| | Host Screen | Remote Desktop | A native VNC client |
|---|---|---|---|
| See the host display | a refreshing still | yes, live | yes, live |
| Click and type in native apps | no | **yes** | yes |
| Works from a phone | yes | **yes, in the browser** | only with a VNC app |
| Needs installing on the machine | no | wayvnc + novnc, one click each | wayvnc |
| Needs installing on the phone | no | **nothing** | a VNC client |
| How it is protected | AgentOS's passphrase | **AgentOS's passphrase** | your SSH tunnel or VPN |
| VNC port exposed | n/a | no — loopback only | no — loopback only |

---

## What the lock actually does

| | |
|---|---|
| **Off by default** | `remote.enabled` starts false, and `enabled` without a passphrase is not a reachable state — the config is re-checked on every load, so hand-editing `config.json` cannot open it. |
| **Refuses to bind** | `agentos serve --host 0.0.0.0` exits with an error unless remote access is properly on. The flag alone is not consent. |
| **Loopback is trusted, for a person** | Using AgentOS on the machine it runs on is unchanged, signed in or not. The kernel decides the source address, so a LAN client cannot forge it. A request naming a host this machine doesn't answer to, one carrying a proxy's headers, and a process Bento started are not given that trust, as below. |
| **Everything else needs a session** | Passphrase or password → PBKDF2-SHA256 (600,000 rounds) → an HMAC-signed cookie. Neither is stored. An account's password made before 0.100.64 moves up to 600,000 rounds at its next sign-in, with nothing for anybody to do. A passphrase moves up the next time it's set, because changing its hash signs every device out. |
| **A sign-in stays where it was made** | The cookie carries the kind of browser, the name you typed for this machine, and whether that was this computer, your network or the internet. Used from another browser, another name, or the internet after being made at home, it stops, says why on the sign-in page, and shows in Oversight. |
| **It lasts as long as you say** | The machine sets how many days a sign-in lasts and how long it may sit with nothing done. Each account may choose shorter for itself. See [How long a sign-in lasts](#how-long-a-sign-in-lasts). |
| **Websockets too** | `/ws` and `/ws/terminal` are gated by hand, because they bypass HTTP middleware — and the terminal one is literally a shell. |
| **Backoff** | Five wrong guesses from one address and it starts waiting, doubling up to an hour. Every attempt is written to the Logs app. |
| **Only from the machine** | `POST /api/remote` is refused unless it comes from somebody at this machine who is its admin. An agent, an app, a process Bento started, or someone already signed in remotely cannot widen access. |
| **Nothing cached** | The desktop shell and the lock screen are the same URL with different answers, so both are `no-store` — a browser can never serve one in place of the other. |
| **Changing the passphrase signs everyone out** | Sessions are signed with the passphrase hash. |

### HTTPS on your network

Remote access used to speak plain HTTP, so a password and the sign-in cookie crossed your Wi-Fi readable by
anything on it. Switch on **HTTPS on your network** in Settings → System → Remote access, or:

```
bento remote --https on     # then restart Bento
```

- **This computer keeps plain HTTP** on `127.0.0.1`: nothing crosses a network there.
- **Every other machine reaches HTTPS** on its own port (8443 unless you set `remote.https_port`). The plain
  port is no longer on the network at all.
- **The certificate is made and signed by this machine.** It names every way the machine is reached (its
  name, `<name>.local`, its addresses, Tailscale's, and any names you added) and is made again when that list
  changes. The authority's key never leaves this machine.

**A phone trusts it once.** Open `https://<this machine>:8443/bento-ca.crt` on the phone (Settings has a
Copy button), then check that the fingerprint the phone shows matches the one in Settings before you
install it. That check is what makes it safe: a download over the network could be swapped, the
fingerprint on this machine's own screen can't.

- iPhone: open the link in Safari, Allow, then Settings → Profile Downloaded → Install, then Settings →
  General → About → Certificate Trust Settings → switch it on.
- Android: download it, then Settings → Security → Encryption & credentials → Install a certificate → CA
  certificate.

From the internet, a public certificate (Tailscale's `tailscale cert`, or a reverse proxy) is still the
better road. Oversight lists remote access over plain HTTP as a finding.

![HTTPS on your network in Settings → System → Remote access: the fingerprint, the certificate download and how a phone trusts it](screenshots/https-card.png)

<img src="screenshots/https-card-phone.png" alt="HTTPS on your network, on a 390px phone" width="300">

![Checked with curl: the plain port only on this computer, HTTPS for the network, refused without this machine's certificate, and a Secure cookie](screenshots/https-terminal.png)

### How long a sign-in lasts

Settings → System → Remote access → **How long a sign-in lasts**, or in a terminal:

```
bento remote --session-days 7 --idle-minutes 30
bento remote --bind-network on      # strictest: a phone that leaves your Wi-Fi signs in again
```

- **Stays signed in for** (days, 30 by default): a cookie ends on this date whatever happens.
- **Signs out after nothing is done for** (off by default): only a key, a tap or a change you make
  counts. A page left open polls the server, and that never keeps it alive. A minute before the end
  the page says so. When it ends, the sign-in page says why.
- **Keep each sign-in on the exact network it was made on**: a sign-in made on 192.168.1.x stops
  working on another network.

On a machine with accounts, each person can choose shorter for themselves under **Just for you**. Nobody
can choose longer than the machine.

![How long a sign-in lasts, in Settings → System → Remote access](screenshots/session-length.png)

<img src="screenshots/session-length-phone.png" alt="How long a sign-in lasts, on a 390px phone" width="300"> <img src="screenshots/session-moved-phone.png" alt="The sign-in page saying a sign-in was used from another browser" width="300">

![bento remote setting the session length in a terminal](screenshots/session-terminal.png)

**Can a cookie be copied?** Yes. A session cookie is like a key: whoever holds it is signed in. Bento
makes it `HttpOnly` (a page's scripts can't read it), `SameSite=Lax`, `Secure` over HTTPS, and binds it
as above, so a copy taken to another browser, another address or out to the internet stops working.
A copy used from the same kind of browser on the same network still works until it expires or goes
idle. Over plain HTTP the cookie crosses your network readable by anyone on it, so keep remote access
on a network you trust, or use Tailscale or HTTPS.

### Two-step sign-in

After the password, a six-digit code from an authenticator app on your phone (Google Authenticator,
Microsoft Authenticator, 1Password, Aegis and the rest all work). A password that leaks then opens nothing.

Set it up in Settings → System → Remote access → **Two-step sign-in**, from your own row in the Users app,
in setup (the step **Add a second step to signing in**), or in a terminal:

```
bento user totp ada            # an account: shows the QR code in the terminal
bento user totp                # a machine with no accounts: guards the remote passphrase
bento user totp ada remove     # an admin, for somebody who lost their phone
```

![Two-step sign-in in Settings → System → Remote access, off, with Set it up and the weekly reminder](screenshots/twostep-card.png)

![Setting it up: a QR code to scan, the key for typing in, and the box for the first code](screenshots/twostep-setup.png)

![Ten backup codes, shown once, with Copy, Download and a tick before Done](screenshots/twostep-backup.png)

<img src="screenshots/twostep-setup-phone.png" alt="Setting up two-step sign-in on a 390px phone" width="300"> <img src="screenshots/twostep-signin-phone.png" alt="The sign-in page asking for the six-digit code after the password, on a phone" width="300">

![The sign-in page asking for the six-digit code after the password](screenshots/twostep-signin.png)

![bento user totp in a terminal: the QR code drawn in blocks, the code typed, and the backup codes](screenshots/twostep-terminal.png)

- You scan a code, then type the six digits the app shows. It switches on only when that works, so a
  bad scan never locks you out.
- You get ten **backup codes**, shown once. Each signs you in once without your phone.
- A code works once. Five wrong codes in a quarter of an hour, from anywhere, and that account waits
  fifteen minutes. Each burst is an alert in Oversight.
- Switching it off needs your password and a code (or a backup code), so a stolen session can't.
- Until it's on, Bento reminds you about once a week, and Oversight lists every account that signs in
  with a password alone while remote access is on.

The secret is kept in this machine's vault, locked with its service key, so that a phone chat can check
a code without your password. Root on this machine could read it. Nothing in Bento shows it again after
the setup screen.

### Your phone chats ask for the code too

With two-step sign-in on, choose **Ask my phone chats for the code after they've been quiet for** (an hour
to a week). After that long with no message, your own paired Telegram or WhatsApp chat has to send the code
before anything runs. Your message waits; send it again once it says Unlocked.

- Only your own paired chat. People you let in are your call, and have no code to give.
- The code is caught before anything reads it: it isn't logged, saved in the conversation, or seen by an
  agent. Telegram deletes it from the chat as well. WhatsApp can't delete a message, so its history keeps
  six digits that have already been used and are worth nothing.
- A chat never asks for your password. Chat history keeps whatever is typed, and a password there would
  stay useful to whoever reads it later.
- It protects against somebody holding your unlocked phone or your Telegram account. If they also have
  your authenticator app on that same phone, it doesn't, so keep the app locked.

---

## What it is not

This is **one shared passphrase protecting one machine**, not multi-user authentication. There are
no accounts and no roles. Sign out every device ends all of its sessions, and changing the passphrase does too.

Without HTTPS on (above) it speaks **plain HTTP**. On the open internet that is never a reasonable trade:
the passphrase would cross the wire in the clear, and so would everything else.

**Do not port-forward AgentOS to the internet.** If you want it from outside your home:

- **Tailscale / WireGuard** — the machine joins your private network and nothing is exposed
  publicly. This is the recommended answer, and it needs no changes here.
- **A reverse proxy you trust** (Caddy, nginx, Cloudflare Tunnel) terminating TLS and adding its
  own authentication in front. Keep the AgentOS passphrase on as well — defence in depth.

### Which names it answers to

A web page can point its own name at 127.0.0.1 (DNS rebinding), and then its requests look local and
same-origin. So Bento only answers to names it knows, and refuses the rest with a 421 saying what to do:

- any IP address, `localhost`, and this machine's own name, including `<name>.local`, `.lan` and `.home`
- Tailscale names (`.ts.net`), a live cloudflared tunnel, and Render's and Fly's names for the service
- what you add: `bento remote --allow-host bento.example.com`, or Settings → Remote access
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
agentos remote --off
```

or the same switch in System Settings. Everything from the network is refused immediately, sessions included,
and anything publishing this machine is stopped (a cloudflared quick tunnel, and `tailscale serve` if it
publishes this port). The socket itself stays bound until the next restart, and the answer says so.
