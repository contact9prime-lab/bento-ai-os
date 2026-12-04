# Security audit, December 2026

This audit asked one question: can an outside agent or an attacker get into Bento and take over the machine?

Five reviews looked at everything reachable from outside. Each finding was reproduced by running it against
the real code before anything was changed. Then it was fixed, and a test was written that fails on the old
code. [How security is tested](security-testing.md) is the standing record; this page is this audit.

## The short answer

**No way in was found for somebody with no account and no link.** Every route was called from another
machine with no session, and only the doors that are meant to be open answered. Each of those refused on its
own check.

**Twenty-seven things were found past that line**, where somebody already has a foothold: an installed app,
a signed-in account that isn't an admin, a linked machine, or a web page or message an agent reads. One was
critical and seven were high. All twenty-seven are fixed.

| Level | Found | Fixed |
|---|---|---|
| Critical | 1 | 1 |
| High | 7 | 7 |
| Medium | 9 | 9 |
| Low | 10 | 10 |

## What was looked at

| Review | What it covered |
|---|---|
| The HTTP doors | Every route and socket, called with no session from another machine, and as a non-admin account |
| Machine to machine | Linked teams, Zeros, the community, the relay, provisioning, standby, ESP32 nodes |
| The gate | Every tool's risk, forged arguments, untrusted content, the ethics check, the app sandbox |
| Injection | Text from elsewhere drawn on a page, and anything that becomes a command line |
| Fetches, files, secrets | What the server downloads, where it writes files from outside, what leaves in a share or a trace |

## Critical

### An installed app could read any file on the machine

- **Who:** whoever wrote an app you installed.
- **What happened:** an app can offer a background service that your agent calls. Bento ran that service in a
  hidden browser, from a file, with access to files switched on. The app's code could read the session key,
  a vault key, another account's home or `~/.ssh`, and reach any service on the machine or the network. The
  agent's call is a safe step, so nobody was asked.
- **Fixed:** the page is never a file. The browser is given the page under the same sandbox the desktop uses
  for an app, so it can open no file. Every request the page makes is checked: this server and the public web
  go through, and loopback and private addresses are refused. The screenshots taken when you publish an app
  use the same door.
- **Proved:** a real browser run. Before: the session key, `/etc/passwd` and a loopback service's token came
  back. After: all three are blocked.

## High

### Any signed-in account could hear or read any file through the voice route

- **Who:** an account that isn't an admin, signed in from another machine.
- **What happened:** the line to speak was handed to the system's voice program as an argument. A line that
  read `-f/path/to/file` was an option, so the program read that file aloud and the audio went back. With
  another option the file's contents came back as text in the error.
- **Fixed:** the words go to the program on its input, never as an argument. A voice must be a plain name. An
  error no longer repeats what the program printed.

### A mission's permissions applied outside the mission

- **Who:** a linked team's question, or a hand-over from chat, reaching a specialist.
- **What happened:** when you switch a mission on, its specialists get the permissions it declared, and those
  are meant to count only while that mission runs. Outside any mission they all counted at once. A
  specialist asked something at the desk could read your mail, run commands and post to a site, because some
  mission was allowed to.
- **Fixed:** a mission's permissions count inside that mission's own runs and nowhere else.

### A failed fetch didn't mark the turn as having read outside content

- **Who:** a git server, a web page, or a tool server that answers with an error.
- **What happened:** content from outside marks the turn, and from then on a step that changes something
  asks you. That mark was only set when the step succeeded. A command that fetched a page and then failed
  brought the page's words in with no mark, so the next risky step ran unasked at full autonomy.
- **Fixed:** a step that ran is marked whether it succeeded or failed. Only Bento's own refusal is not.

### The untrusted mark was lost when work was handed to a department, a huddle or a mission

- **Who:** a linked machine allowed to ask your agent, or anyone at a Zero's screen. Also any web page your
  agent read before handing work on.
- **What happened:** handing work to one specialist carried the mark. Handing it to a department, calling a
  huddle or running a mission started a clean run. A linked machine's task wrote into the hub's memory with
  nobody asked.
- **Fixed:** all three carry what the asking turn had read.

### The ethics check was skipped by wrapping a command

- **Who:** an agent talked into it by something it read.
- **What happened:** the check refuses `rm -rf ~` and refuses pointing an attack tool at a machine that isn't
  yours. It read the first word of each command. `bash -lc 'rm -rf ~'`, `eval`, `if true; then …`,
  `cd ~ && rm -rf *`, `cp /dev/zero /dev/sda`, `proxychains nmap …`, `uvx sqlmap …` and others walked past
  it.
- **Fixed:** it reads through shells, `eval`, shell keywords, `cd`, wrappers and launchers (docker, ssh,
  `python -m`), and refuses a write to a raw disk by any program. Twenty wrapped forms are in the tests, with
  ten ordinary commands that must still pass.

### Installing skills from a repository could copy any file into a skill

- **Who:** any signed-in account, or a repository somebody is talked into installing.
- **What happened:** a repository can hold a link to a file elsewhere. The install followed it, so a
  `notes.md` that pointed at the session key became a skill holding the key. It also replaced a skill of
  yours that had the same name, and git followed a redirect to an address nobody had checked.
- **Fixed:** links are checked out as text, git follows no redirect and reads nobody's settings, and an
  install never replaces a skill that came from somewhere else.

### The credential scan missed most current key formats

- **Who:** nobody has to attack. You share an agent or publish a skill, and a key goes with it.
- **What happened:** the scan that stops a credential leaving recognised older key shapes. Ten of eleven
  current ones passed, among them OpenAI project keys, GitHub fine-grained tokens, Stripe keys, signed
  tokens and database addresses with a password. A tool server's address and arguments travelled as they
  were, with a key in the address.
- **Fixed:** the scan knows the shapes providers issue now. A server's address and arguments are scrubbed
  before they travel. A trace masks more names and takes a private key block whole.
- **One thing for you:** the website's registry keeps a copy of these rules, and its weekly check will say
  they differ until that copy is updated to match.

## Medium

| Finding | Fix |
|---|---|
| A page fetched by an agent could use 1.8 GB of memory from 600 kB on the wire | Downloads are capped as they unpack |
| An Isolated Tenant's admin could aim a provider at an internal address and read the answer in an error | That address must be on the public internet unless the machine's admin sets it |
| After reading your mail, an agent could be told to fetch an address with the mail in it | After mail or calendar is read, an address that carries data asks first |
| A read-only git command ran a program the folder's own settings named | Shell git ignores those settings; a folder that names a program for diffs asks; the two network reads are no longer "safe" |
| A linked machine could reset its question budget by naming a new task each time, and fill a disk with files | An hourly ceiling per link that no word of theirs resets, and a cap on its folder |
| A linked machine could name its own "relay" and make this one connect to a private address | A relay must be on the public internet, and no redirect is followed |
| A trained model's instruction text could write its own lines into the model file | No run of quotes survives, so the text can't close its block |
| Several tools that return other people's words didn't mark the turn | Seven more are marked, and so is an agent app's own shell when it fetches |
| A routine's step replayed at the app door skipped "a radio's change is asked every time" | The door passes the step's risk like the agent loop does |

## Low

| Finding | Fix |
|---|---|
| A non-admin could learn whether a path exists in another account's home, and its size | The ethics check doesn't look at places outside your account |
| A non-admin saw every shared folder and who it was for | Only what is shared with them |
| Open doors were matched by how a path starts, so `/api/users/whoever` opened without a session | A whole path, or a path under one that ends in a slash |
| A non-admin's mail settings could knock on this machine's own ports | A mail host must be on the public internet unless the machine's admin sets it |
| In a Zero's own chat a device tool found the machine by name, and two Pis can share a name | By certificate |
| Files from another machine could be written through a link that pointed nowhere yet | A new file only, never through a link |
| An update branch name was written unchecked | A plain name that starts no option |
| A line number on a page and a catalogue link were drawn as given | A number, and an `https` address only |
| Two git reads that go to the network counted as reads of the folder | They ask |
| A task name from another machine was kept whole, however long | Held to 64 plain characters |

## What held

These were attacked and nothing gave.

- **No session, no way in.** Every route and method from another machine with no session. Only the open
  doors answered, and each refused on its own check.
- **Forged arguments.** A model can't write the fields the agent loop fills in (which mission, which chat,
  which site, the untrusted mark).
- **The run bridge.** Loopback only, its key compared in constant time, the offered tools enforced by name.
- **App tokens and the origin check.** An app's frame can't call the desktop's routes.
- **The address guard.** Pinning, every redirect, and the odd ways to write a private address.
- **Linked machines.** Every request but pairing needs a certificate that was pinned when the link was made.
  A spoofed announcement can't set a machine up or move a link.
- **Command lines.** Nothing is run through a shell with data in it. Hosts and users are checked and quoted,
  and passwords never reach a command line.
- **Pages.** Text from elsewhere is escaped where it is drawn, in every place that was read.

## What isn't covered

Said plainly, so nobody reads more into this than it is.

- **Not every line of every page was read.** About a third of the places where a page builds markup were
  read by hand. The rest were scanned by a script. Settings, the Network tab and the notifications list are
  among those not read line by line.
- **macOS wasn't run.** The voice fix covers `say` the same way, by reading its manual and its options.
- **An attacker with root, or with the disk in their hands**, is outside what Bento can defend. The
  [threat model](security.md) says what does and doesn't help there.
- **The ethics check reads commands.** It doesn't read intent, code that opens its own connections, or a
  command you type in your own terminal. It still doesn't cover turning a firewall off or flooding a host
  with `ping`.
- **A name can change its answer** between Bento's address check and the connection that follows, in the
  two places where another program does the connecting (git, and the hidden browser).
- **An agent app's own tools** never reach the gate. They run in a jail that hides your home.

## The tests

`tests/test_audit_2026_12.py` holds one test for each fix, a hundred in all. Run against the code from
before the fixes, the ones that describe a fix fail and the controls pass. The controls check that ordinary
commands and ordinary text are still left alone.

Three key shapes have no example in that file. The host this repository lives on refuses a push that holds
anything shaped like them, made up or not, so their rows are checked by name.

The whole suite was run on the combined code afterwards. The result is in
[How security is tested](security-testing.md).

## Watching it from now on

An audit is one day. [Oversight](oversight.md) is the part that keeps looking: what is working, who can
reach what, findings with their fixes, a hold for one thing and a pause for everything, and a report on a
schedule that says what changed.
