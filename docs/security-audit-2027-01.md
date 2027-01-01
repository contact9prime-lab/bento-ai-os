# Security check, January 2027

This check asked whether the month of work since the [December audit](security-audit-2026-12.md) had opened anything.
It covered everything added from 4 December 2026 to version 0.157.0: about 99,000 added lines in 125 new modules and
240 new or changed routes.

Four reviews read the changes separately. Each finding was run again by somebody who hadn't written it, then fixed,
and a test was written that fails on 0.157.0. Where a script had broken something, the same script was run again on
the fixed version.

## The short answer

**No way in was found for somebody with no account.** The new routes were called from another machine with no
session, as an account that isn't an admin, as an installed app, and from a foreign web page. Each refused what it
should.

**Twelve things were found past that line.** All twelve are fixed in 0.158.0.

| Level | Found | Fixed |
|---|---|---|
| Critical | 0 | 0 |
| High | 7 | 7 |
| Medium | 2 | 2 |
| Low | 3 | 3 |

Most are in the newest part: goals that act by themselves, and the switches that let them ask less.

## High

### One account's missions and schedules were sent to every signed-in account

- **Who:** anybody with an account on a computer that has several. A computer with one account was never affected.
- **What happened:** a chat's words go only to its owner's screens. Missions, schedules and reminders used the older
  sender, which goes to every open screen. Another account's browser received a schedule's prompt and answer, a
  reminder's words and a mission's thinking. The page didn't draw most of it. It was still there to read.
- **Fixed:** the rule is the other way round now. Everything goes to the account whose work it is. A short closed list
  of things true for the whole computer (an update, a theme, a restart) goes to everybody, and a test keeps anybody's
  words off that list. Window titles go to the admins and to whoever sits at the computer.
- **Proved:** two accounts on a running server. Before, the second received seven of the first one's events. After, none,
  and the first still received its own.

### A yes in advance covered an order it shouldn't

- **Who:** a page or a message that talks a mission's agent into it.
- **What happened:** you can allow one kind of order in advance, up to an amount. Bento reads the parts of each call to
  check it. A call could carry the real amount inside one part, and a second part beside it with the same name and a
  small number. Bento checked the small one, and 9,999 went out.
- **Fixed:** a call whose parts can't be told apart is never covered. It waits for you.

### A mission's order went out through a colleague

- **Who:** a mission's agent, by mistake or talked into it.
- **What happened:** what would leave this computer is held when the mission's own agent does it. When that agent asked a
  colleague, the colleague's step wasn't seen as the mission's. A colleague with a lasting permission sent a real order
  for a goal that was still practising on paper.
- **Fixed:** a step belongs to the goal through every hand-over, so it's held or written down as the mission's own would be.

### Go all in let code run with your own access and didn't say so

- **Who:** a page that a goal read, on a computer whose sandbox can't start.
- **What happened:** the ordinary switch for this shows a warning of its own. Go all in turned it on silently.
- **Fixed:** it's a tick of its own on the Go all in card, with what it means, and it's off until you tick it. Without it,
  steps that need code are skipped and listed.

### Go all in left a lasting permission behind

- **What happened:** to let go of something on hold, it also wrote the permission that hold was about, for good. The
  permission stayed after the goal ended and counted outside it.
- **Fixed:** it lets the hold go and writes nothing. **If you pressed Go all in on 0.157.0**, look in **Permissions → Rules →
  What you said yes to** for lines that say *from Go all in*, and take back any you don't want.

### Code in the sealed sandbox could leave a program behind for later

- **Who:** a page or a mail your agent read.
- **What happened:** sealed code has no network and may change files only in the sandbox folder. That folder holds your
  projects, and a project's `.git` folder holds programs git runs by itself. Code could write one, and it would run
  later, outside the sandbox, when you used git there.
- **Fixed:** in a turn that read something from outside, `.git`, `.github`, editor tasks and agent settings are read-only to
  sealed code. One it makes is renamed and named in the answer.
- **Run in a real sandbox:** the rule for code after outside content was tried with bubblewrap itself. It couldn't write or
  move a repository's `.git`, what it made there was set aside, and its ordinary files stayed
  (`tests/test_sealed_auto.py`).

### The GitHub token in Settings was everybody's, and in clear

- **Who:** an account that isn't an admin, on a computer where an admin had pasted a token in Settings.
- **What happened:** the token was the computer's. Another account's agent could clone that admin's private repositories
  with it. It was also saved as plain text in `config.json`.
- **Fixed:** the token belongs to the account that pasted it and is kept in that account's vault. On the first start after the
  update, a token already there moves to the first admin. The GitHub sign-in in Projects was always each account's own.

## Medium

| Finding | Fix |
|---|---|
| A schedule you ask for isn't asked about twice. Only its time was compared with your words, so a pasted mail that said "every day at 9:30" answered for a job you never asked for | It has to be one short request in your own words, with no quotation and no "don't". The job itself has to come from it too: an address, or a word like post, buy or delete, must be yours |
| The card for an app's schedule could show a reminder's words while the job ran other instructions | The card shows the instructions that will run |

## Low

| Finding | Fix |
|---|---|
| The secret of this computer's own Google or Microsoft sign-in app was in `config.json` | In the computer's vault |
| An agent could rewrite what a schedule does, or start a paused one, with no card | It asks. Moving a running one to another time is still free |
| A page a mission may save in its own folder could load a picture from another address, if the address was written in an unusual way | The page is read the way a browser reads it, and anything from another address is refused |

## What held

- **The new routes.** All of them, in the four roles above. Files are named by the server, never by the caller, and links
  out of a folder are refused.
- **Text that becomes a page.** A flyer an agent draws, a picture an AI draws for the Stage, and packages from the registry
  were given scripts, frames and addresses in many forms. None ran.
- **New command lines.** No name from outside reaches one as an option.
- **Approved scripts.** A changed script asks again, and so does one changed through a link.
- **Amounts.** `1e1`, `5,0`, a negative number, a list or a word is never read as an amount.
- **Outside AI apps.** Every change asks you, and its key reaches nothing else.
- **Another account's pages.** 248 reading routes were called as the second account. None returned the first one's data.

## What wasn't covered

- The Town's drawing code and the reel player were read only in part. Both run with no network.
- The sealed sandbox wasn't started, as said above.
- An agent app's own tools, when you let it use them in a chat, still don't reach the gate
  ([Security](security.md#an-agent-cli-as-the-brain)).

The tests are in `tests/test_audit_2027_01.py`.
