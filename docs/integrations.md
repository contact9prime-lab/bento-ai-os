# Integrations

Bento connects to your phone, to external tool servers, and to the host desktop.

---

## Telegram

Control the agent from anywhere. Setup:

1. On Telegram, message **@BotFather** → `/newbot` → copy the bot token.
2. Open the **Telegram** app in Bento, paste the token, and enable the bridge.
3. Send **any** message to your new bot. The **first private chat** to do so becomes the owner;
   everyone else is listed and can be enabled or disabled per chat.

Once paired, the agent has all of its tools over Telegram — build apps, change settings, run jobs, get
reports. When it hits a risky action, it sends inline **Allow / Deny** buttons and waits for your tap
(unless autonomy is Full).

### The admin console

Telegram is also how you **operate** the machine when you are not at it. The paired owner gets
commands; every other enabled chat can only converse.

| | |
|---|---|
| `/help` | the list below |
| `/status` | model, autonomy, and whether a turn is running |
| `/model` `[id]` | what answers now and what could. `/model <id>` switches to a provider's model, `/model claude-code fable` to an installed agent and one of its models |
| `/agents` | the specialists this machine has |
| `/office` | the office right now, as a picture: each room, its people, and who is busy with what |
| `/run <agent> <task>` | hand a task to one of them |
| `/flows` · `/flow <name> [input]` | standing missions, and running one now |
| `/tools [search]` | what the agent can do |
| `/logs [n\|search]` | the operator diary, plus what was recently denied or asked about |
| `/perms` | who has been granted what |
| `/new [name]` | start a new session. The one before is kept |
| `/sessions` | your sessions in this chat, newest first, with a button to go back to each |
| `/resume <number\|name>` | go back to an earlier session, with everything that was said in it |
| `/clear` | wipe this session's messages |
| `/updown [on\|off]` | a message when the agent goes offline or comes back |
| `/steps [on\|off]` | while the agent works, one message that shows the steps (on by default) |
| `/companies` | your companies, with a button to open each |
| `/company [name]` | the open company and its departments; with a name, open that one |
| `/people` | who may talk to the agent here, and who wrote and is waiting |
| `/groups [on\|off]` | whether the agent answers in group chats, and the groups a message came in from, each with a button |
| `/here [name]` | said in a group: send that goal's or mission's news there. `/here not name` brings it back to your own chat |
| `/members <group>` | who wrote in a group and whether each is answered, with a button to allow or block each, and one to answer only the people you pick |
| `/allow <@name\|chat id>` | let somebody in. Somebody who hasn't written yet is let in on their first message |
| `/block <@name\|chat id>` | stop somebody talking to the agent |

### Watching it work

While a turn works, the chat gets one quiet message that fills in as it goes: a hand-over to a
department, its desk taking it, each person it gives a piece to and their steps, the bosses signing
it off, the auditor, the finish. It's edited in place, so it doesn't buzz, and the answer comes after
it. A quick answer gets no steps. `/steps off` turns it off for this channel.

![What Telegram shows while Finance works](screenshots/telegram-steps.png)

The commands appear as Telegram's **Menu** button and `/` autocomplete — Bento registers them
itself (`setMyCommands`) when the bridge starts and again when a chat becomes the owner, so there
is nothing to type into BotFather and no hand-kept copy to go stale. The menu is scoped: the
owner's chat sees the console, every other enabled chat sees only `/help`, `/status`, `/clear` and the
session commands (`/new`, `/sessions`, `/resume`),
because offering somebody a command they will then be refused is worse than not offering it. If
the menu ever looks out of date, restart the bridge from the Telegram app — publishing happens on
start. (Telegram clients cache the list briefly; it can take a minute to appear.)

### From the desktop to your phone

In Chat, **➤ Phone** sends the open chat to Telegram or WhatsApp. You pick what goes and which chat gets it:

- **Carry the chat on there.** That chat on your phone picks it up with everything said so far. The session the
  phone had is kept, and `/sessions` lists both.
- **The last answer**, as a message.
- **The story**, as the pictures and video a phone gets. The Stage has the same ➤ button.

The list shows only your own account's chats: yours, people you let in, and groups that are answered. A group
row says everyone in it will see what you send. A WhatsApp chat whose 24-hour window is closed is greyed with
the reason. Only you can do this; your agents can't. Each send is a row in the Ledger.

A chat that belongs to your phone (started there, or carried on there) stays in step both ways. What you say on
the phone shows on the desktop, and what you say at the desk in that chat goes to the phone too: "💻 You, at the
desk:" with your question, then the answer. That only happens while the phone chat is on that session; after
`/new` or `/resume` on the phone, the old session's desk turns stay on the desktop.

![The Phone button in Chat, sending a chat to Telegram or WhatsApp](screenshots/send-to-phone.png)

Chat's **Channels** tab lists every session of a phone chat under that chat, marks the one open on the phone,
and ＋ starts another from the desktop.

![A phone chat and its earlier sessions listed in Chat](screenshots/channel-sessions.png)

Two things about it are deliberate. **A command is never a way around the gate:** `/run` is
`delegate` and `/model` is `configure_agentos` (or `set_engine` when it names an agent such as Claude Code), so each goes through the same policy decision,
the same Allow / Deny buttons and the same audit row as the equivalent action at the desk — a
console that bypassed policy would be a second, unaudited way to use the machine. And **reading
works while it is busy**, because "what is it doing" is exactly the question you ask when it is
in the middle of something.

**Adding people.** There are three ways, and they all end in the same allowed chat:

- They write to the bot. You get a message with **Allow** and **Block** buttons, and a toast on the
  desktop.
- You name them first, with `/allow @theirname` on Telegram or under Settings → Channels →
  Telegram → *Also allow*. They're let in on their first message.
- You tick them in the People list on the Telegram card.

An allowed person talks to your agent under your settings and permissions, in a conversation of
their own. Only the owner can run the console.

**With accounts on the machine**, each account's bot starts polling when the server starts, so a
phone works after a restart with nobody signed in. One bot can only be polled once: if two
accounts use the same bot token, the first keeps it and the other's log says why.

**Chat management:** the Telegram app shows every user, group and **channel** that has reached the
bot, with the owner badged and an enable/disable toggle for each. Only enabled chats can talk to the
agent. Connect more channels by adding the bot to a group (as a member) or to a broadcast channel (as
an admin) — new arrivals start blocked until you permit them in the app. (In groups, a bot only sees
messages that mention it unless you disable privacy mode via BotFather.)

**Group chats are off until you turn them on.** A bot can be added to any group, so a group is
answered only when two things are true: **Answer in group chats** is on (the Telegram app, or
`/groups on` from your phone), and you enabled that group. While it is off the agent says nothing
in any group. The first message from a new group reaches you on your own chat with **Allow this
group** and **Block**; allowing one turns group chats on. `/groups` lists every group a message
came in from with a button for each, and `/groups off` stops all of them while keeping your picks.
Everybody in an enabled group can talk to the agent. A machine that already had a group enabled
keeps answering it.

**Who may talk, as tables.** The Telegram app lists **People** and **Groups and channels** in two
tables: who, whether they are answered, when that was decided and by whom (you on Telegram, an
account at the desktop, the allow-list, or pairing), how many messages, and when they last wrote.
Under each group is everybody who wrote to the agent there. A group answers **everybody in it** or
**only the people you pick**, and either way you can block one person. You are always answered.
Decisions made before this was recorded read "not recorded". WhatsApp's card has the same people
table.

**A request to let somebody in goes to the account that owns the channel.** It is asked on that
account's owner chat (Telegram buttons, or `/allow <number>` on WhatsApp), and on its desktop. A
new WhatsApp number is also asked on the account's Telegram when that is paired, and a new Telegram
person or group on the account's WhatsApp (`/allow tg:<chat id>`).

**Groups are asked about as soon as they appear.** On Telegram the bot is listed, and you are
asked, the moment it is added to a group or made an admin there, so no message is needed. Telegram
only gives a bot the group messages that mention it, start with / or reply to it, unless it is an
admin or privacy mode is off (@BotFather → `/setprivacy` → Disable); the Telegram app and the
request say so when that applies. A group the bot was already in shows up once you make it an admin.
On WhatsApp, groups work through the QR-code link (the Business API does not carry them): the first
message in a group asks you, nothing is said there until you allow it, and then the agent answers
when somebody mentions it, replies to it or uses its name. Approvals for a group's turn come to
your own chat, never into the group, and a person you block in a group is not answered.

**Settings → Channels → Authorization** lists every person and group from Telegram and WhatsApp,
waiting first, with Allow and Block. In a terminal it is `bento channels who`, and
`bento channels who --allow tg:<id>` or `--allow wa:<id>` decides one.

A group the bot is not in yet is added with **Add the bot to a group** there (or the link `/groups`
prints on your phone), which opens Telegram's own "add to a group" screen.

**Approvals reach you on every channel, the same card.** Every approval for an account (a chat at
the desk, a department's step, a mission, a phone turn) is shown on your screens and sent to your
Telegram and your WhatsApp when they are paired. The first answer counts, and the other cards close
and say it was answered elsewhere. The first row of **What Bento tells you** switches each phone off; a chat
that started on Telegram or WhatsApp is still asked there. A group's question goes to your own chat.
In a terminal: `bento channels approvals`, and `--set telegram=off` (with `--account <name>` on a
machine with accounts).

**So does everything else Bento has to say.** [What goes where](#what-bento-tells-you-and-where) is yours to choose.

**Letting somebody in before they write.** That toggle only exists once there is a row, and there is
no row until somebody has messaged you — so on its own it means a colleague has to be turned away
first and then found in a list. The **Also allow** field is the standing list, written in advance:
`@usernames` or numeric chat ids, comma separated. Anyone named there is admitted on their first
message. It is one field on the channel, so it is the same list in all three faces:

```
bento channels telegram --set 'allow=@bob, @sam'     # over SSH, no desktop needed
bento channels telegram                              # read it back
```

**Everybody else is refused, and the refusal is written down.** A stranger messaging your bot used
to leave a log line indistinguishable from a message that was answered, so *"has anyone else been
trying to reach my agent?"* could not be answered from the record. Every refusal is now logged with
who, what they sent, and how many times they have tried — every time, not only on the first message,
because a sustained attempt that shows up once and then goes quiet is the case you most want to see:

```
[telegram] refused X (333) — not paired and not on the allow-list
           {'chat_id': 333, 'username': '', 'msg_count': 2, 'text': 'hello?'}
```

Filter for them in the Logs app, or `bento logs --kind telegram`.

**Telegram is an IO gate:** it is one of the permission framework's surfaces. Any grant can be scoped
to `telegram` (or kept off it) in the Permissions app — a rule permitted on all surfaces flows
everywhere; scoped rules only apply on their gates, and blocked IO is denied and logged. See
[Security → IO gates](security.md).

### What Bento tells you, and where

Once a phone is connected, what Bento has to say comes there by itself. **Settings → Channels → What Bento
tells you** is one table: a row for each kind, a switch for each phone.

![Settings, Channels, What Bento tells you: whose notifications, a master switch, and a table of kinds with a switch for Telegram and one for WhatsApp](screenshots/channel-notices-desk.png)

| Kind | What comes |
|---|---|
| Steps that need your yes | The approval card, with its buttons. |
| Questions from goals and missions | The question and its answers. |
| Today's step for a goal | In the morning, with *I did it* and *Not today*. |
| Finished work and results | A mission's or schedule's answer, an app you asked for, a long chat answer when you've left the page. |
| What failed or fell behind | A mission, schedule or build that didn't work, and anything put on hold. |
| Reminders you asked for | At their time. Muting everything doesn't stop these. |
| People and machines asking for you | A linked team's message, or a machine that wants to join. |
| Notes from your agents and apps | What they send with a notice of their own, four an hour from each at most. |
| Updates and news about Bento | A new version, a suggestion, a machine that's ready. |
| Security and device alarms | Always sent. There's no switch, so nobody can be kept from hearing them. |

- **Each account has its own.** Whoever looks after an account can set it too: pick the person under
  **Whose notifications**. They can change it back, and both changes are in their Ledger.
- **A schedule that runs every few minutes** tells you when it fails, and keeps its answers in Missions →
  History. One that runs at a time of day sends each answer.
- **Once each, and not at night.** Nothing that can wait comes between 22:00 and 8:00, and a message your
  agent already sent you itself isn't repeated.
- **From the phone:** `/news` says how it is set. `/mute`, `/mute today`, `/mute results`, `/mute updates on
  whatsapp` and `/unmute` change it, and each Telegram message has a 🔕 button.
- **A goal can talk in a chat of its own**, so several goals don't fill one chat:
  [a chat of its own for a goal](goals.md#a-chat-of-its-own-for-a-goal). The ones that do are listed under the table,
  each with **Back to my chat**.

<img src="screenshots/channel-notices-phone.png" alt="What Bento tells you on a phone: the master switch, and each kind with a switch for Telegram and WhatsApp" width="300">

In a terminal:

```
bento channels news                              # the table; with accounts, everybody's
bento channels news --account bo --mute results  # or a kind on one phone: "results on whatsapp"
bento channels news --place "pottery class=Pottery group"   # that goal's news goes to that group; "pottery class=" brings it back
```

Notices on a phone's own lock screen are apart from this: [Notifications on your phone](remote-access.md#notifications-on-your-phone).

---

### Your Claude connectors

Bento decides what every run acts on. When Claude Code answers for Bento (in chat, a department,
a mission or a schedule) it has only Bento's own tools: the connectors you added in Claude
(Supermetrics, Gmail, Canva…) are switched off in those runs, so each service goes through Bento's
vault, permissions, ethics and ledger.

To bring them over, open **Store → Connectors → From your Claude → Look at my Claude connectors**, or run
`bento mcp claude`. Bento asks Claude Code for the list (names and addresses only; Claude's own
sign-ins never leave it) and shows each one:

- **Ready**: press **Bring in** (or **Bring in all**), then sign in once in your browser. Its tokens
  are Bento's, in your vault.
- **Ready, private address**: some connectors are an address with a token in it (a personal
  server, a CRM's per-user address). That address goes into your vault and is masked everywhere.
- **Runs a program**: a local server is a command on this machine. Add it in Store → Connectors, where the
  command is shown before it runs.
- **Not answering**: it doesn't work in Claude either, or uses the older SSE connection Bento
  doesn't speak.

```
$ bento mcp claude
  + supermetrics            https://mcp.supermetrics.com/mcp   Sign in once in your browser.
  + solarplay               https://solar-play.onrender.com/mcp/t/…   Its address holds a private token, so it goes into your vault.
  ✗ invideo                 https://mcp.invideo.io/sse         Uses the older SSE connection, which Bento doesn't speak.
$ bento mcp claude all
```

Only an admin can do this: the Claude Code on the machine is signed in as its owner.

## MCP tool servers ("channels")

The **Model Context Protocol** lets Bento connect to external tool servers, giving the agent new
abilities. Add them in the **Store**, under **Connectors** — the
catalog covers the most renowned servers, one click each, and prompts for whatever credential the
service needs. You can also add a custom `stdio` (command) or `http` (URL) server.

### The Connectors page

![Connectors: what is yours with each service's own icon and how it stands, and everything else you can connect](screenshots/connectors.png)

**Store → Connectors** shows what you have connected first, each with its own icon and how it stands, then everything else, by what it is for: money, pictures
and video, work, marketing, the web, developers, and tools that run on this computer. Press one to open its page.

![Higgsfield's own page: ask about it, sign out, how often it was used, and things to ask](screenshots/connectors-page.png)

![The same page on a phone, with Sign out beside Ask about it](screenshots/connectors-phone.png)

| On its page | What it tells you or does |
|---|---|
| **Ask about it**, Try asking | Opens a chat with the question already in it |
| What it can look up | Reading. It just happens |
| What it can change | Your agent asks you first. The menu beside each one changes that |
| Who uses it | The missions and agents that may, and who did in the last 30 days, read from the Ledger |
| **Sign out** | Bento forgets the sign-in and asks the service to end it too. It stays signed out until you press Sign in |
| **Switch off** | It rests and keeps its sign-in |
| **Remove** | It leaves your list. Nothing is deleted at the service |

A connector that is let in by a key signs out by forgetting the key. When a service has no way to be told, Bento says so, and you can take Bento off in that service's own settings.

**Where the icons come from.** Bento asks each service's own website for the icon it shows on a phone's home screen and keeps it for a month. None of them ship with Bento. For services in
the catalogue whose site only answers a person's browser, it asks DuckDuckGo's icon service; that list is the same for everybody, so it says nothing about you. A connector you added
yourself is asked of its own site only. No icon means a tile with its first letter.

### Tools that only read

Each tool in Store → Connectors says whether it only reads or changes things. The server's own mark is
the default; you can say otherwise per tool. A tool that only reads doesn't stop to ask after the
agent has read something from outside (a page, another tool's answer), because reading more can't
act on anything. A tool that changes things still asks.

![Connectors: a server's two tools, one marked only reads by its server, one that changes things](screenshots/mcp-reads-desk.png)

### Connectors: what Bento knows, and everything published

The Store's **Connectors** tab lists the services Bento can connect right away, and its search covers the public
[MCP registry](https://registry.modelcontextprotocol.io) — thousands of community-published
servers — and turns any result into a working integration:

![The Store's Connectors tab: a search, what you have connected, then services you sign in to](screenshots/store-connectors-desk.png)

1. **Search as you type** for a capability ("weather", "postgres", "calendar"…). The public
   registry API is slow (15-25s per request), so Bento syncs the whole catalog into a local
   index in the background (`~/.agentos/mcp_index.json`, refreshed daily) and searches it
   locally in milliseconds. Until that copy is complete, a search also asks the registry
   online, so a half-downloaded copy never hides a server. The curated catalogue (below) is
   always listed first: searching `higgsfield` gives Higgsfield's own server before any
   look-alike.
2. **Install with consent** — nothing installs silently. You confirm *"build around this?"*,
   supply any API keys (or leave them for later — the server stays disabled until they're set
   in the Store, under Connectors), and the config is written for you (npm → `npx`, PyPI → `uvx`, remote →
   `http` with header templates).
3. **The MCP Registry** records every installed server as a first-class entry — where it came
   from, how it runs, what it needs — visible via `GET /api/mcp/registry` and behind the 📖
   buttons in the Store's Connectors tab.
4. **Documentation is generated automatically**: each registry entry gets a manual page in the
   **Docs** app (`mcp/<name>.md`) covering its tools (refreshed when the server connects),
   configuration keys, and the permissions that govern it.
5. **Build on top** — after installing, the Store offers to build an AI-native desktop app
   around the new server in App Studio, with a permission manifest scoped to
   `mcp.use · mcp:<name>/*` that you approve at install.

The agent can drive the same flow conversationally: `discover_mcp_servers(query)` searches the
registry, and `install_mcp_server(...)` — always approval-gated — installs after you say yes.

### The curated catalogue: first-party servers the registry does not list

The public registry is a *publishing* registry — a vendor appears in it only if that vendor
chose to publish there, and most of the well-known ones did not. Searching it for
`higgsfield` returns **nothing**; searching for `canva` returns third-party imitations and
Canvas-LMS courseware, with no official server among them. Their servers are real and
running; they are announced on the vendor's own domain instead.

So Bento ships a short curated list (`agentos/mcp_catalog.py`) of servers it knows exist,
merged **ahead of** registry results in the Connectors search and shown as its own section in the MCP
Servers app. Every entry was probed live before being added, and
`packaging/dev/probe-catalog.sh` re-checks them all on demand.

| Server | Category | What it adds |
|---|---|---|
| Higgsfield | Media & creative | video, image, audio and 3D generation; upscale, reframe, publish |
| Canva | Media & creative | designs, brand templates, folders, exports |
| Replicate | Media & creative | thousands of open image/video/audio models |
| fal | Media & creative | fast hosted generative media |
| Figma | Media & creative | read designs and components to build from |
| Notion | Productivity | pages and databases |
| Linear | Productivity | issues, projects, cycles |
| Supermetrics | Marketing & analytics | social and ad numbers (Instagram, Facebook, Google Ads, GA4 and more), and posting to social accounts |
| Zerodha Kite | Finance & markets | your Zerodha account, quotes and price history; its hosted server can't place orders |
| INDmoney | Finance & markets | net worth, holdings, mutual funds and SIPs, prices and option chains; it reads and can't place orders |
| Upstox | Finance & markets | holdings, positions, funds, orders, quotes; asks you to sign in again about once a day |
| Runway | Media & creative | video and images from text, a picture or a character reference |

All twelve sign in with **OAuth in your browser** — there is no key to paste. Two rules keep
the list honest, and both are enforced by review rather than by hope:

- **Nothing goes in unprobed.** The endpoint must answer an MCP `initialize`.
- **Dynamic Client Registration is required.** That is what makes connecting one click. A
  server that needs a hand-made OAuth app cannot be one click, so it stays out —
  `mcp.stripe.com` is real, and deliberately absent for exactly this reason. (Stripe is
  still available as an API-key preset, below.)

Add one from anywhere:

```
bento mcp catalog              # what is on offer
bento mcp add canva            # add it and start sign-in
bento mcp list                 # what is connected, and what is waiting for you
bento mcp signout canva        # forget the sign-in, and tell Canva to end it
```

### Catalog & authentication

**Essentials — no key needed:** Playwright (browser automation), Filesystem, Fetch, Memory
(knowledge graph), Sequential Thinking, Git, Time, SQLite, Everything (test server).

**Web & search:**

| Server | Auth | Where to get it |
|---|---|---|
| DuckDuckGo | none | — |
| Context7 (library docs) | none | — |
| DeepWiki (ask about any GitHub repo) | none | — |
| Microsoft Learn | none | — |
| Brave Search | `BRAVE_API_KEY` | brave.com/search/api (free tier) |
| Tavily | `TAVILY_API_KEY` | app.tavily.com (free tier) |
| Exa | `EXA_API_KEY` | dashboard.exa.ai/api-keys |
| Perplexity | `PERPLEXITY_API_KEY` | perplexity.ai → Settings → API |
| Firecrawl | `FIRECRAWL_API_KEY` | firecrawl.dev → API keys |
| Hugging Face | optional token | hf.co/settings/tokens (works anonymously) |

**Developer & data:**

| Server | Auth | Where to get it |
|---|---|---|
| GitHub (official, remote) | personal access token | github.com/settings/tokens |
| Postgres | connection string | your database |
| MongoDB | `MDB_MCP_CONNECTION_STRING` | Atlas → Connect → Drivers |
| Supabase | `SUPABASE_ACCESS_TOKEN` + project ref | supabase.com/dashboard/account/tokens |
| Sentry | OAuth (browser sign-in) | — |
| Vercel | OAuth (browser sign-in) | — |
| Kubernetes | local kubeconfig | — |
| AWS Docs / Cloudflare Docs | none | — |

**Apps & SaaS:**

| Server | Auth | Where to get it |
|---|---|---|
| Notion | `NOTION_TOKEN` (integration secret) | notion.so/profile/integrations — then share pages with the integration |
| Linear | OAuth (browser sign-in) | — |
| Atlassian (Jira & Confluence) | OAuth (browser sign-in) | — |
| Slack | `SLACK_BOT_TOKEN` + `SLACK_TEAM_ID` | api.slack.com/apps → OAuth & Permissions |
| Airtable | `AIRTABLE_API_KEY` | airtable.com/create/tokens |
| Stripe | secret key (`sk_…`) | dashboard.stripe.com/apikeys (restricted key recommended) |
| Figma | `FIGMA_API_KEY` | Figma → Settings → Security |
| Google Maps | `GOOGLE_MAPS_API_KEY` | console.cloud.google.com → Credentials |
| Zapier (8,000+ apps) | personal MCP URL | mcp.zapier.com |
| ElevenLabs | `ELEVENLABS_API_KEY` | elevenlabs.io → API keys |

### How auth is wired

- **stdio servers** get API keys as **environment variables** (`"env": {...}` in the server's
  config entry) — the catalog prompts you and stores them in `~/.agentos/config.json`.
- **http servers** authenticate with **request headers**, typically
  `"headers": {"Authorization": "Bearer <token>"}`.
- **Curated OAuth servers** (Canva, Higgsfield, Notion, Linear, Figma, Replicate, fal, Supermetrics)
  authenticate **natively** — Bento speaks OAuth 2.1 itself (`agentos/mcp_oauth.py`):
  it discovers the authorisation server from the `401`, registers itself dynamically,
  runs the code+PKCE exchange and refreshes the token when it expires. No Node, no
  subprocess, no bridge. Tokens live under the account's own home in `oauth/`, one file per
  server name and address at mode `0600`, so another account naming a server the same gets
  nothing. **Sign out** deletes both the tokens and the client registration, so the next
  sign-in genuinely asks again.

  Each server gets its own callback path (`/api/mcp/oauth/callback/<name>`), which is how
  two simultaneous sign-ins are told apart. On a **headless machine** nothing can open a
  browser, so `bento mcp connect <name>` prints the URL for you to open anywhere — set
  `mcp_oauth.redirect_base` in `~/.agentos/config.json` when the box is not reachable at
  `127.0.0.1` from wherever you open it.

### Signing in, from wherever you are

Press **Sign in** on a server's card. The service's page opens in a new tab, and once you
approve it sends you back to Bento, which keeps the tokens.

- **It comes back to the address you're using.** When you reach Bento over https (remote
  access, Railway), the service sends you back there. Otherwise it's this machine's own
  loopback address and the port Bento is really on.
- **When it can't come back** (a phone on plain http, a tab on another computer), Bento asks
  for the address the tab ended on. Copy it from the browser's bar and paste it; the code in
  it finishes the sign-in.

![On a phone, the box that takes the address the sign-in tab ended on](screenshots/mcp-signin-paste-phone.png)

- **It stays signed in when Bento restarts.** Bento renews the sign-in by itself when it has run out.
  A few services don't allow that (Zerodha's Kite is one), and those ask you again when their own
  session ends.
- **A sign-in you didn't start reaches you.** When your agent adds a server that wants a
  sign-in, or another screen started one, a toast says so with a Sign in button.
- **Bento finds out what a server wants.** A server added by address that turns out to want a
  sign-in is switched to signing in by itself. One that can't be reached, isn't an MCP server,
  or wants a key says so on its card in a sentence, instead of a bare error.
- Safari blocks a tab opened after a wait, so the tab is opened the moment you press the button.

![Higgsfield's card on a phone](screenshots/mcp-signin-card-phone.png)

### Native or an extension: your ways

Often your agent could do a job itself and an extension could do it too: a product video
with its own tools, or with Higgsfield. When nothing is recorded for that kind of work, it
starts the way that fits and asks in one line which you want from now on. Your answer is kept
as a **way**, for the company you're in (or every company, if you say so) and, when it was
about one agent's work, for that agent. After that a request about that kind of work is told
your choice first, and the agent doesn't ask again. If the server you chose isn't connected,
it says so and offers to connect it rather than quietly doing it another way.

![How you want things done, in Settings → Companies](screenshots/ways-settings-desk.png)
![How you want things done on a phone, with Forget beside each way](screenshots/ways-settings-phone.png)

A way is a preference, not a permission: every step still passes your permissions. See and
forget them in **Settings → Companies → Your ways**, or from a terminal:

```
bento ways                                       # what is kept
bento ways set "product videos" mcp:higgsfield   # for the open company (--everywhere, --agent NAME)
bento ways forget 3                              # or: bento ways forget all
```

### Which service do you use?

Some work needs an account somewhere: trading needs a broker, a video needs a video model, invoices
need your accounting software. When you ask for that kind of work and nothing connected can do it,
your agent searches for the services people in your country use, then asks which one you have.

![The agent searched for brokers and asks which you have an account with, with a button for each](screenshots/needs-which-broker.png)
![The same question on a 390px phone, with a button for each broker](screenshots/needs-phone-which-broker.png)

**The list comes from a search, every time.** Your agent names the services it knows for that work
and your country. Each name is then looked for in four places: Bento's checked list, the public
MCP registry, npm and GitHub. The kind of work is searched as well, in case there is a service
nobody named. Nothing is limited to a list written into Bento, so it works for any kind of work:
brokers, video tools, accounting, cabs, shops.

For each service it tells you what was found:

| What it says | What it means |
|---|---|
| Ready to connect, checked by Bento | One step. You sign in to the service in your own browser. |
| Published by the service itself | In the public registry under the service's own name. |
| Written by somebody else | A connector a third party wrote. If it is a package, it runs a program on this machine. |
| A GitHub repository | Not ready to install. The agent reads its README and tells you what it runs and needs first. |
| Nothing found | No connector anywhere. It says so. |

Pick one and it connects it. You confirm on a card every time, whoever wrote the connector.

![One card to connect INDmoney: it says the address it connects to and that nothing runs on this machine](screenshots/needs-connect-card.png)

- A match has to name the service. The registry matches letters, so a search for "Dhan" also
  returns "Dhanvrit"; that is left out.
- Your country comes from **Settings → Language & region**, or from the computer's time zone when
  you haven't set it. The agent says which it used.
- It doesn't ask twice. Once a service of that kind is connected it is used, and a
  [way](#native-or-an-extension-your-ways) you recorded is followed without the question.
- A general question ("what is a mutual fund?") is just answered, with no search.
- For trading, the agent is told never to place, change or cancel an order you didn't ask for in so
  many words. Kite's and INDmoney's hosted connectors can't place orders at all.
- What a search returns from the registry, npm or GitHub is somebody else's text. The turn is
  treated like any other read from outside: a risky step after it asks you.

The buttons are in Chat. On Telegram, WhatsApp and in a terminal the agent asks the same question
in words and you answer by name.

```
bento services                                       # the kinds of work Bento recognises, and what it already knows
bento services stock trading --names "Dhan, Fyers"   # search for these, and for the work itself
bento services book a cab --names "Uber, Ola"        # any kind of work
```

![A terminal: bento services searching for brokers, and bento suggest showing the soul line before and after](screenshots/needs-terminal.png)

- **Older OAuth presets** (Sentry, Atlassian, Vercel) still run through the
  [`mcp-remote`](https://www.npmjs.com/package/mcp-remote) bridge: the first connection opens a
  browser tab where you sign in; the token is cached in `~/.mcp-auth` afterwards. These need
  Node, which is the trade-off native OAuth removes.

A connected server's tools appear to the agent as `mcp_<server>_<tool>` and to built apps via
`appTool(...)`. You can also just ask: *"add the playwright channel," "remove the git server."*

MCP tools are treated as risky by default (they call external services), so they ask for approval
unless autonomy is Full.

> Running MCP servers usually requires `npx` (Node) and/or `uvx` on your machine.
> Keys and sign-in tokens are kept in the vault, never in `config.json` (see [vault.md](vault.md)).

---

### Every part of Bento has its tools

Your agent can read, make and change each part of Bento, whichever AI it runs on:

| Part | Read | Make | Change |
|---|---|---|---|
| Goals | `goal_status` | `goal_save` | `goal_update` |
| Projects | `project_list`, `project_status` | `project_create` | `project_edit`, `project_push`, `project_pr` |
| Companies | `company_status` | `new_company`, `add_to_company` | `company_edit`, `open_company`, `department_task` |
| Missions | `list_flows`, `mission_status`, `schedule_list` | `create_flow`, `schedule_task` | `run_flow`, `enable_flow`, `schedule_change` |
| Agents | `agent_list` | `create_subagent` | `agent_edit`, `set_agent_brain`, `delegate` |
| Apps | `app_list`, `read_app_data` | `create_app` | `ask_app`, `update_app_data` |

Making a project, changing an agent and turning a mission on always ask you first, on a card that
shows what you're agreeing to. No tool deletes a goal, a project, a company, an agent or an app. You do
that on its page.

### Use Bento from another AI app

Claude Desktop, Claude Code in your own terminal, Cursor and other apps that speak MCP can work with
the same parts.

1. Open **Settings → Permissions → Other AI apps**.
2. Say which app it is, tick the parts it may reach, and choose whether it may ask for changes.
3. Press **Make its key**, choose where you're adding it, and copy the lines shown. The key isn't
   shown again.

![Settings, Other AI apps, with one app connected](screenshots/other-ai-apps.png)

What to expect:

- **It reads freely, and asks before it changes anything.** The card on your screen or phone names the
  app. This is so at every autonomy level, and there is nothing to remember.
- **It reaches only the parts you ticked**, never your files, mail, memory, settings or a terminal. What
  it reads leaves Bento for that app and its AI, so tick what you're happy to share.
- **A slow step doesn't fail.** While it waits for you, or a department works, the app is told it's
  still going and asks again with `bento_result`.
- **With nobody at a screen and no phone paired, a change is refused** and the app is told why.
- **Disconnect** ends its key at once. Permissions, Oversight and the ledger show the app by name.
- From another machine it needs an address that reaches Bento ([remote access](remote-access.md)).
  Over plain http the key can be read on the way, and the card says so.

In a terminal:

```
bento mcp key "Claude Desktop" --parts goals,projects --days 30
bento mcp key "My terminal" --read-only
bento mcp keys                    who is connected, and when each last called
bento mcp drop "Claude Desktop"
bento mcp stdio                   what an app starts when it can't take an address
```

## Skills

Skills are reusable procedures the agent loads with `use_skill` before starting a matching task.
The **Skills** app (and the Store's **Skills** tab) ships a catalog of renowned open-source
skills — every entry is **MIT or Apache-2.0 licensed**, so they can be pulled and built on freely:

| Skill | License | Source |
|---|---|---|
| Superpowers (pack: TDD, debugging, planning, code review, …) | MIT (repo-wide LICENSE) | github.com/obra/superpowers |
| React Best Practices | MIT (declared in its SKILL.md) | github.com/vercel-labs/agent-skills |
| Skill Creator, MCP Builder, Webapp Testing, Frontend Design, Canvas Design, Algorithmic Art, Brand Guidelines, Theme Factory, Internal Comms | Apache-2.0 (per-skill LICENSE.txt) | github.com/anthropics/skills |

Every license above was verified against the actual LICENSE file or frontmatter, not the README.
Deliberately **excluded** despite being in those repos: the `docx`/`pdf`/`pptx`/`xlsx` document
skills (source-available, not open source), `doc-coauthoring` (ships no license grant at all), and
the other Vercel skills (no repo-level LICENSE and no per-skill declaration). Install those
manually if their terms work for you.

You can also install from any git repo or raw `.md` URL: repos are scanned for `SKILL.md` files
(one skill per folder, YAML frontmatter for name/description), falling back to all `*.md` files.
The agent's system prompt lists installed skills and connected MCP servers each turn, and instructs
it to load a matching skill before starting a task and to prefer MCP tools in their domain.

---

## Native applications

The **Applications** app is a searchable grid of **every program installed on your computer**, with
their real icons. Click one to launch it on the host desktop. The agent can do this too —
*"open Firefox," "launch the calculator."*

### Running windows in the taskbar

Bento's taskbar shows the **native windows open on your desktop** (Firefox, editors, file managers,
etc.) next to its own windows. Click one to **switch to it** (raise/focus), or right-click to close
it — so Bento acts as a real shell over your running apps. The agent can do it too:
*"switch to Firefox," "what windows are open?"* (`list_windows`, `focus_window`).

> **Requirement:** this needs an **X11 session** with `wmctrl` installed
> (`sudo apt install wmctrl`). Under a **Wayland** session the list stays empty and the taskbar shows
> nothing, because Wayland restricts window control for security — log into an X11 session (e.g. the
> Xfce/X11 option at the login screen) to enable switching and closing native windows from Bento.

---

## System control

The **Quick Settings** wires the OS to your real hardware:

- **Sound** — volume slider and mute (PipeWire/`wpctl`).
- **Battery** — charge level and state (`upower`).
- **Network** — current connections (`nmcli`).
- **Native settings** — buttons that open the system's Sound, Wi-Fi, Bluetooth, Display, Power, and
  Background panels.

A tray indicator in the taskbar shows volume and battery at a glance; click it to open the Control
Center. The agent can also control this: *"set the volume to 30," "mute," "open sound settings."*

---

## Files & reports

The **Files** app browses your workspace (`~/AgentOS` by default). Click a folder to navigate;
click a file to **open it in your system browser or its default app** — reports, images, PDFs, and
documents all open natively.

When the agent finishes research or analysis, it saves a formatted **report** to `~/AgentOS/reports/`,
which shows up in Files and opens in your browser. Reports can also be delivered to Telegram in the
same step. Ask for one directly — *"research X and save a report"* — or schedule it as a recurring
job.

### other things -- PC 

 Plus the app studio should be able to use the MCPs as well for the connection to get more information that
  permission should be taken in the app and installed as a manifest for the appllication and it can be added to
  pre-requsite if its install on the third party os to install that as well (Distribution made easy). Once the
  permissionsa re give it can be revoked as well by the user too. This is important to be in control. The Apps
  permission should flow through the policy framework. The policy framework has to be made more robust to support such
  service mesh permissions. Permission to Interact, Permission between apps, Permissions between Agents, Permissions
  between Services etc. Permissions to use the skills, Permissions to use the MCP, Permissions to use the LLMs. All
  should be defined in the manifest of the Permission framework. That is single source of gate of the control plane.
  Also the subagents should be able to be use this framework for the controls etc. Policy is most important for things
  to work.