# WhatsApp

Your agent, on the app you already have open. Same conversation, same memory, same
tools, same permission prompts as at the desk — a reply on your phone continues the
thread you started this morning.

This brings a conversation **in**, to your agent — the only kind of channel
Bento offers. (An earlier build also listed platforms "carried" by the Hermes
gateway, which could deliver out but were answered by a different agent; that tier
was removed.)

There are **two ways to connect it**, and they fail in opposite directions. Pick
one in Settings → Channels → WhatsApp; the card shows whichever is live.

| | **WhatsApp Web link** | **Business (Cloud) API** (default) |
|---|---|---|
| Setup | scan a QR from your phone | Meta developer account + 4 values |
| Reachable from the internet? | not needed | a public HTTPS webhook is required |
| Can it message you first? | yes, always | only within 24h of your last message |
| Official? | **no** — see the warning below | yes |
| Good for | trying it, a machine you use | unattended jobs, anything you rely on |

## The WhatsApp Web link

Linking from Settings → Channels or with `--pair` switches the mode for you — choosing to link IS choosing the transport, so there is no dropdown to set first.

Scan a QR code and this machine becomes a linked device, exactly like WhatsApp on
a laptop. Nothing to register, nothing to expose, and no 24-hour window — a
scheduled briefing can reach you at 08:00 whether or not you spoke to it
yesterday.

> **It is unofficial.** It emulates a linked WhatsApp Web device using
> [Baileys](https://github.com/WhiskeySockets/Baileys) (MIT). WhatsApp does not
> support this and **has banned accounts for automating on it**. Prefer a spare
> number. Bento says this on the install card too — nothing downloads before
> you have read it.

It needs **Node.js**; the bridge is a small Node program that ships with Bento
(`agentos/wa_bridge/`) and fetches its own dependencies on request, because there
is no maintained Python client for the protocol. Install it from the
WhatsApp card, or:

```
bento channels whatsapp --set mode=baileys
bento channels whatsapp --pair               # draws the QR in the terminal
bento channels whatsapp --unpair             # forget the credentials
```

The terminal path exists because a headless Pi over SSH is exactly where a
standing WhatsApp channel earns its keep and exactly where you cannot open a
settings page.

**Unlinking deletes the credentials.** `~/.agentos/whatsapp/session`
is a complete WhatsApp session — equivalent to the phone for sending and reading —
so "unlink" removes it rather than merely disconnecting. A factory reset takes it
too.

## The Business (Cloud) API

## Two ways in — pick one

| | **Linked device (Baileys)** | **Business Cloud API** |
|---|---|---|
| Setup | scan a QR from your phone | Meta app + business verification |
| Needs a public HTTPS address | **no** | yes (a tunnel) |
| 24-hour reply window | **no** | yes — it cannot speak first to a silent chat |
| Supported by Meta | **no** — see the warning below | yes |
| Extra dependencies | Node.js + ~60 MB | none |

Both reach **this** agent, with your memory, tools and permission prompts. They are
mutually exclusive per number; switch with the link in Settings → Channels → WhatsApp.

### The linked device, in three steps

```
bento channels whatsapp --pair       # prints a QR in the terminal
```

or in the desktop: **Settings → Channels → WhatsApp → Link with a QR code**. Then:

1. Install the bridge when asked — MIT (Baileys), needs Node.js, ~60 MB. Nothing is
   downloaded until you say yes.
2. On your phone: **WhatsApp → Settings → Linked devices → Link a device**, and scan.
   The code rotates every ~20 seconds; the screen refreshes itself.
3. Message it once from your phone. The first chat to write becomes the owner.

`bento channels whatsapp --unpair` unlinks the device and forgets the paired chat.

> **This one is unofficial.** It works by emulating a linked WhatsApp Web session.
> WhatsApp does not support it and has banned accounts for automating on it. Use a
> spare number if that matters to you. This is stated on the install screen too — it
> is your account, and the choice is yours to make with the risk in view.

Two smaller differences worth knowing: approvals arrive as **numbered replies**
(`1` deny, `2` allow once, `3` allow and remember) because a linked device has no
interactive buttons; and only **direct messages** are read — groups and status
updates are ignored.

## What the Cloud API needs

![The WhatsApp channel in Settings: the four Cloud API fields, the callback URL to paste into Meta's console, the paired number, and whether the 24-hour window is open](screenshots/channels-whatsapp.png)

Four values from [developers.facebook.com](https://developers.facebook.com) — create
an app, add the **WhatsApp** product, and it hands you a test number to start with:

| | Where it comes from |
|---|---|
| **Phone number ID** | WhatsApp → API Setup. Not the phone number — the numeric id beside it. |
| **Access token** | WhatsApp → API Setup. The 24-hour test token works for trying it; create a **system user token** before you rely on it, or the channel will simply stop tomorrow. |
| **App secret** | App settings → Basic. Used to prove a webhook delivery really came from Meta. |
| **Verify token** | Any string you invent. You paste the same one into Meta's console. |

Set them in **Settings → Channels → WhatsApp**, or from a terminal:

```
bento channels whatsapp --set phone_number_id=123456789012345 \
                        --set access_token=EAAG… \
                        --set app_secret=… \
                        --set verify_token=whatever-you-like --on
```

## The webhook

WhatsApp does not poll; Meta calls **you**. So this machine has to be reachable from
the internet over HTTPS.

Turn on a public tunnel in **System Settings → Remote access**, and the WhatsApp card then
shows the exact callback URL to paste — something like
`https://your-tunnel.example/api/whatsapp/webhook`. `bento channels whatsapp` prints
the same URL, or the sentence saying why there isn't one yet.

In Meta's console: **Configuration → Edit**, paste the callback URL and your verify
token, save, then **subscribe to `messages`**. If you forget the subscription
everything looks correct and nothing ever arrives.

Every delivery is checked against `X-Hub-Signature-256` before it is parsed. Without
an app secret configured, deliveries are refused rather than trusted — this is a
public URL, and an unverifiable one is worse than none.

## Pairing

Message the number from your phone. The first chat to write becomes the owner and is
told so. Every other number is told this machine is not theirs; you can allow one
individually from the WhatsApp card. Approvals arrive as three reply buttons — Deny,
Allow once, Allow & remember — and only the owner's taps count.

**Allowing a number before it writes.** The card can only toggle a number that has
already messaged you, so on its own it means a colleague has to be refused first and
then found in a list. The **Also allow** field is the standing list, written in
advance, and it works on both transports:

```
bento channels whatsapp --set 'allow=+44 7700 900123, +1 555 0100'
```

Write the number however it is printed — spaces, dashes, brackets and a leading `+`
are all fine, and it still matches the bare digits WhatsApp actually delivers.

**Every refusal is logged.** An unknown number reaching your agent used to leave a
log line indistinguishable from a message that was answered. It is now recorded every
time, with the number, what was sent and how many attempts it has made:

```
[whatsapp] refused Someone (999) — not paired and not on the allow-list
```

## The 24-hour window

This is WhatsApp's rule, not ours, and it is the one thing that will surprise you:

> Outside 24 hours from your last message to it, Meta will not carry a free-form
> message. Only a pre-approved template is allowed.

So a scheduled 08:00 briefing **cannot** reach a chat that has been silent since
Sunday. Bento does not paper over this:

- The card says whether the window is open right now.
- `whatsapp_send` refuses with that sentence and the fix — say anything to the
  number and it reopens for a day — rather than a bare API error.
- A **job** that delivers to WhatsApp is told to `save_report` *first* and message
  second, so a refused send loses nothing.
- For genuinely unattended work, Telegram or Reports is the right delivery.

## Which transport a job should use

An unattended job should prefer the **link** transport or Telegram. On the Cloud
API the 24-hour window means an 08:00 briefing cannot reach a chat that has been
quiet since Sunday, so a WhatsApp job is told to `save_report` **first** and
message second — a refused send then loses nothing.

## Pictures: the Office and its comic strips

WhatsApp gets the Office the way Telegram does (see [the Office](office.md)): `/office`
sends a picture of who is at work right now, a turn in which your agents talked ends with
a comic strip of what they said (every word is also in the caption), and the Office's
**Snap** button sends the roll call without you asking. `whatsapp.comics: false` in the
config stops the strips.

Both transports carry pictures. Over the Cloud API the picture is uploaded to Meta first
and sent by its media id, and the 24-hour window applies to it exactly as to text. Over a
linked device it goes over the same bridge as your messages, with no window.

## Videos: a story that builds something

When an answer builds something in 3D, or is a blueprint, WhatsApp gets a video of it with sound
after the pictures, as Telegram does (see [the Stage](stage.md)). `/clips off` goes back to
pictures only, and `/clips on` brings them back.

## What Bento tells you here

A question, today's step, a schedule's answer, a failure or a note from an agent comes here by itself, with
numbers to answer by. [What goes where](integrations.md#what-bento-tells-you-and-where) is a table you choose from.
The [24-hour window](#the-24-hour-window) counts for these as well: on the Cloud API they arrive only
if you wrote in the last day. `/mute` stops them.

`/goals`, `/missions` and `/projects` list yours with numbers, and a mission's update comes
[with its picture](goals.md#goals-missions-and-projects-from-the-phone).

## Watching it work

While a turn works, the steps come as short messages every few seconds: a hand-over to a
department, each person it gives a piece to, the sign-offs and the finish. A WhatsApp message can't
be edited, so there are a few at most a turn, and a quick answer gets none. `/steps off` turns them
off, and `/steps on` brings them back.

WhatsApp plays only mp4 and takes 16 MB. A bigger video is made smaller first, which needs
ffmpeg on this machine. The same refusals apply as to text and pictures.

## What it is allowed to do

`whatsapp` is a real IO gate, like `gui` and `telegram`, so permissions can be scoped
to it: "may fetch pages when I ask from WhatsApp" is expressible, and shows in the
Permissions app like any other rule. Its posture (Settings → Channels → WhatsApp →
Permissions) sets how far the channel is trusted independently of who is asking —
"Ask me first" is a sensible default for a channel you use from a phone in public.

## Troubleshooting

| What you see | What it is |
|---|---|
| Card says "Meta cannot reach this machine yet" | No public HTTPS address. Turn on a tunnel in System Settings → Remote access. |
| Meta's console says the callback URL failed | Verify token mismatch, or the tunnel was down when you saved. |
| Nothing arrives, no errors anywhere | You did not subscribe to `messages` in Meta's console. |
| Worked yesterday, dead today | A 24-hour test token expired. Create a system user token. |
| Logs show "refused an unsigned webhook delivery" | Wrong app secret — or something that is not Meta is POSTing at you. |
| Sends refuse with "24 hours" | Cloud API only. The window closed — message the number, or switch to the link transport. |
| "could not reach WhatsApp in 25s" | The bridge started but its connection was blocked. A corporate proxy or firewall in front of `web.whatsapp.com` does this. |
| "the phone unlinked this device" | Somebody removed it under Linked devices. Scan again. |
| The install card says Node.js is missing | The link transport is a Node program. Install Node 18+. |
