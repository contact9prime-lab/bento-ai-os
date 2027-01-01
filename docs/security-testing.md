# How Bento's security is built and tested

This page says what protects a Bento machine, which code does it, and how each part was tested. It also
says what has not been tested yet. [Security & threat model](security.md) explains the design; this page is
the evidence.

## The rules it is held to

The owner set four rules, and every change below is checked against them:

1. **No AI overrules security.** No model, at any autonomy level, can change a security setting, a grant,
   the gate or the sandbox.
2. **No AI touches the security files.** The gate's code, the keys, the accounts and the settings are out of
   every agent's reach.
3. **A change is noticed.** If a security file changes, a watcher sees it, says so on every screen and stops
   the agents.
4. **An attack is flagged.** Failed sign-ins, forged tokens and refused steps are recorded and raise an alert.
   The AI is told so it can warn you, but it decides nothing.

## How it was tested

**An audit first.** Nine review areas covered the whole codebase: about 112,000 lines, 136 modules and 587
routes. Each finding was checked by a second reviewer that hadn't written it, and most were proved with a
small script against a copy of the code. That found 97 issues, 12 of them critical.

**A fix for each finding, with a test that fails on the old code.** Every fix comes with a test that describes
what must stay true. Each new test was run against the code from before the fix, to show it fails there, and
against the fix, to show it passes. A test written only against the new code proves nothing about the hole.

**The whole suite after every merge.** The full suite runs on the combined code after each group of fixes is
merged. The latest run is at the end of this page.

**Real runs, not only tests.** Some things only show up for real:

- A real Claude Code turn ran in the jail, on a copy of a real machine's data with Bash turned on. It could
  not read the settings, the session key or `~/.ssh`. It could not write `policy.py`. Its call to Bento's own
  API was refused, and that raised a security alert. Ordinary work in the workspace worked.
- A resumed session remembered the previous turn from inside the jail. A task handed to a department through
  the team door ran its desk, its review and its audit.
- A file in the code tree was changed while the server ran. Within a minute the agents stopped, a new turn
  was refused, and the alert named the file. A process started by Bento could not clear the hold.
- All 46 desktop apps were opened in a real Chrome under the new content security policy, with no false
  refusals. Script planted in a theme, a report and an app page did not run on the desktop.
- Throwaway servers were run with accounts, to check a non-admin is refused at the machine's routes, and
  with DNS rebinding and a jailed shell, which were refused.

## Running the security tests safely

Bento controls the machine it runs on: networking, power, the screen. A test server on a throwaway home is
still on the real machine. So the tests run inside a bubblewrap jail where `/run` is empty: there is no
system or session D-Bus, so nothing a test does can reach NetworkManager, logind or systemd. Your homes are
read-only in there. Check the jail works before you trust it:

```sh
bwrap --ro-bind / / --dev /dev --proc /proc --tmpfs /run --tmpfs /tmp \
  gdbus call --system --dest org.freedesktop.NetworkManager \
  --object-path /org/freedesktop/NetworkManager \
  --method org.freedesktop.DBus.Properties.Get org.freedesktop.NetworkManager NetworkingEnabled
# expected: "Could not connect". If it answers, the jail is not doing its job.
```

Give the test run a throwaway `HOME` and `AGENTOS_HOME` too. The suite opens `AGENTOS_HOME` when it is
imported, so without that it writes your real database. Never test a route that changes the machine as an
admin. Test that a non-admin is refused, or replace the program it runs.

## The layers, and the tests that hold each one

| Layer | What it stops | Code | Tests |
|---|---|---|---|
| Host check | A web page that renames itself to `127.0.0.1` driving your Bento (DNS rebinding) | `remote.host_allowed` | `test_perimeter.py` |
| Real loopback only | Turning remote access off and leaving the network let in | `server._authed` | `test_perimeter.py` |
| Process check | Code Bento started (an agent's shell, a CLI, a tool server) using your access over loopback | `agentos/peercheck.py` | `test_peercheck.py`, `test_perimeter.py` |
| Sessions | A copied cookie after sign-out, a password change or a role change; guessing another account's password | `users.py`, `remote.py` | `test_perimeter.py` |
| Machine routes | A non-admin using machine-wide controls | `agentos/machineroutes.py` | `test_machine_routes.py` |
| Account walls | A non-admin's workspace, files, tool servers or sign-ins reaching another account | `users.workspace_problem`, `mcp_client.stdio_launch` | `test_account_reach.py`, `test_mcp_accounts.py` |
| Sockets | A socket message acting as another account, or stopping or steering their work | `server` `/ws` handler | `test_ws_owner.py` |
| The page | Outside text running as script on the desktop: themes, files, app pages, names in menus | CSP in `server.security_headers`, `esc`/`jsq` | `test_web_headers.py`, `test_theme_shell_sandbox.py`, `test_ui_handlers.py`, `test_app_origin.py` |
| The gate's inputs | A shell line that looks read-only and writes or runs; a tool that wasn't offered; a model naming its own space; one "always" covering a whole program | `policy.py`, `tools.shell_parse` | `test_gate_inputs.py` |
| No AI control | A model changing security settings, the gate's code, its soul or the theme of every browser | `configure_agentos`, `develop_agentos`, `ALWAYS_ASK` | `test_tools_cannot_reach_security.py` |
| Protected files | Any agent reading keys and accounts or writing settings and code, whatever its grants | `agentos/protected.py` | `test_protected.py`, `test_jail.py` |
| The jail | A jailed command seeing other homes, the server's keys, other processes or the session bus | `tools.bwrap_argv` | `test_jail.py` |
| Agent CLIs | Prompt text read as a flag; a folder's settings running a hook; a CLI's shell outside a jail | `executors.jail_cli`, `prompt_of` | `test_cli_jail.py` |
| Fetches | An agent or app reaching this machine, the LAN or cloud metadata | `agentos/netguard.py` | `test_net_guard.py` |
| File opens | A link swapped between the check and the read | `agentos/safeopen.py` | `test_jail.py` |
| Time travel | A forged checkpoint writing anywhere | `timetravel.py` | `test_timetravel.py` |
| Watcher | A change to the code or a security file going unnoticed, or an agent clearing the hold | `agentos/integrity.py` | `test_integrity.py` |
| Ledger | Rewriting or deleting ledger rows without it showing | `memory.verify_chain` | `test_integrity.py` |
| Signed updates | An update that isn't signed by your key being taken as verified | `updates.SIGNING_KEYS` | `test_integrity.py` |
| Security record | An attack leaving no trace; an alert flood; an attacker's words reaching a model | `agentos/secevents.py` | `test_secevents.py` |
| Other machines | A Zero, a linked team, a community member or a cloud standby reaching past what it was given | `teamlink`, `pool`, `provision`, `zero`, `standby` | `test_zero_boundaries.py`, `test_pool.py`, `test_provision.py`, `test_standby.py`, `test_teamlink_request.py` |
| Devices | A password sent to a machine nobody checked; network names carrying terminal escapes | `remoteinstall.require_pin`, `netscan` | `test_device_install.py`, `test_network.py` |

The security tests are in 20 new test files with about 500 tests between them, plus tests added to files
that already existed.

## The December 2026 audit

A second audit asked what somebody outside can reach: the HTTP doors, the doors between machines, the tool
gate, text that becomes markup or a command, and what the server fetches and gives away. Five reviews ran
separately, and each finding was run again by somebody who hadn't written it before anything was changed.

No way in was found for somebody with no account and no link. Twenty-seven things were found for somebody
who already has a foothold (an installed app, a non-admin account, a linked machine, a page an agent reads):
one critical, seven high, nine medium and ten low. All are fixed.
[Security audit, December 2026](security-audit-2026-12.md) lists each one with what an attacker could do,
the fix and what held.

| Layer | What changed | Test |
|---|---|---|
| An app's page in a hidden browser | Never a file, the desktop's sandbox, every request checked | `test_audit_2026_12.py` |
| The gate | A mission's permissions only inside that mission; a failed fetch marks the turn; every hand-over carries the mark; data-carrying addresses ask after private mail | `test_audit_2026_12.py` |
| The ethics check | Reads through shells, `eval`, `cd`, wrappers and launchers; refuses a raw-disk write by any program | `test_audit_2026_12.py`, `test_ethics.py` |
| Shell git | A folder's own settings start nothing on a read | `test_audit_2026_12.py` |
| What travels | The credential scan knows current key shapes; a server's address and arguments are scrubbed | `test_audit_2026_12.py`, `test_agentbundle.py` |
| What is fetched | Capped as it unpacks; a tenant's provider and a non-admin's mail host stay on the public internet | `test_audit_2026_12.py` |
| Between machines | An hourly ceiling per link, a folder cap, a relay only on the public internet, a Zero found by its certificate | `test_audit_2026_12.py` |
| The voice route | Words go to the program on its input, never as an argument | `test_audit_2026_12.py` |

Each new test was run against the code from before its fix. The ones that describe a fix fail there. The
rest are controls, which check that ordinary commands and text are still left alone.

The full suite on the combined code, on 2026-12-04: 7,662 passed, 17 skipped, none failed.

The run before that one had a single failure, in a model-training test. It was a real fault in code the
audit hadn't touched. A training job wrote "starting" after it had started its worker, so a worker that
finished first had its "done" replaced, and the job then read as failed. It only showed late in a long run.
It is fixed, with a test that fails on the old code.

On the build machines one more test failed now and then, on the code from before the audit too: the hidden
browser for an app's background service gave up after 30 seconds. Two things were found. A message bus that
accepts a connection and never answers holds that browser's start (30.1 seconds and a failure before, 0.3
after it stopped asking the bus). The build machines still failed with that fixed, so their first start is
slow for a reason that isn't pinned down. The browser now gets 90 seconds to start: with one that takes 35
seconds, the old code failed at 30.0 and the new one answered at 35.4. The message says which wait ran out,
and the test prints how long each part took.

## The January 2027 check

A month later, four reviews went over everything added since: 125 new modules and 240 new or changed routes. Nothing
was found for somebody with no account. Twelve things were found past that, seven of them high, and all are fixed in
0.158.0. [Security check, January 2027](security-audit-2027-01.md) lists them.

| Layer | What it stops | Code | Tests |
|---|---|---|---|
| Whose screen | One account's missions, schedules and reminders reaching another's | `server.MACHINE_EVENTS`, `broadcast` | `test_audit_2027_01.py` |
| A goal that acts | A post, an order or a message leaving without a yes, a second time, or through a colleague | `pursuit.held`, `pursuit.of_run` | `test_pursuit.py`, `test_audit_2027_01.py` |
| A yes in advance | A call over its amount, to somebody else, or that can't be read | `pursuitallow.covers`, `unclear` | `test_pursuit_allow.py`, `test_audit_2027_01.py` |
| Working without asking | Code reaching the network or leaving the sandbox folder | `pursuitfree.py`, `tools.sealed_argv` | `test_pursuit_free.py`, `test_sealed_auto.py` |
| Go all in | The switch giving more than it says | `pursuitallin.py` | `test_goal_all_in.py`, `test_audit_2027_01.py` |
| A chat's mode | A mode reaching past the hold, ethics, hands or a deny rule | `policy.chat_mode` | `test_chat_mode.py` |
| Saved scripts | A script changed after you approved it | `agentos/scripts.py` | `test_scripts.py` |
| A yes said in words | Somebody else's words answering a card | `agentos/saidso.py` | `test_ordinary_jobs.py`, `test_audit_2027_01.py` |
| Held permissions | The same question over and over, and a hold nobody hears of | `agentos/holds.py` | `test_permission_hold.py`, `test_holds.py` |
| Outside AI apps | A key reaching a shell, files, mail or settings | `agentos/bentomcp.py` | `test_bento_mcp.py` |
| Code an AI draws | A Stage picture reaching the network or the desktop | `agentos/bigscene.py` | `test_big.py` |
| Recordings | A password shown to a model; a mission playing changed steps | `agentos/recordings.py` | `test_recordings.py`, `test_recording_missions.py` |
| GitHub and projects | One account using another's GitHub; a push to the main branch | `gitlink.py`, `projects.py`, `vault.py` | `test_projects.py`, `test_github_one_click.py`, `test_audit_2027_01.py` |
| Lock-screen notices | A command or a title on a lock screen; a notice sent to a stranger's address | `agentos/webpush.py` | `test_web_push.py` |
| Connections | Code reaching a new address unseen | `agentos/netwatch.py` | `test_netwatch.py` |

**Watching it afterwards.** [Oversight](oversight.md) reads the same records every day: what is working, who
can reach what, and findings such as a rule for anything or something refused again and again. It holds one
thing or pauses every agent, and no agent can use it. `test_oversight.py` holds it.

## What is not proved yet

These are open, and nothing above should be read as covering them:

- **One OS user for everyone.** Every account and every agent still runs as the OS user that installed
  Bento, which here can use sudo and docker. The jail and `protected.py` are what keep accounts apart
  today. A separate OS user per account is designed and on the roadmap:
  [An OS user per account](design/os-accounts.md).
- **Same-user code outside the jail.** A process running as your user, outside Bento's jail, can edit
  files. The watcher notices; only `bento integrity lock` (the code owned by root) stops it, and that
  command has not yet been run on a real machine.
- **Signed updates need your key.** `SIGNING_KEYS` ships empty. Until you make a key and pin it, updates say
  "unsigned" and are not verified.
- **A community with no vote.** A community member that's been broken into can lead while the real leader
  is away. Leadership is checked against a signature from the machine that founded the community, but there
  is no quorum.
- **The sealed sandbox in this check.** The machine it ran on can't start bubblewrap, so the newest sandbox rule was
  tested with a stand-in for the code.
- **Not run on:** macOS, where the jail profile is
  untested; a real `sshd`, which was a stand-in; a real WebKitGTK session for the desktop host bridge.
- **The network stays open in the jail,** so an agent's command can still reach the internet and abstract
  sockets. The process check is what keeps it from acting as you on loopback.
- **Pages were not all read by hand.** The December audit read about a third of the places where a page
  builds markup and scanned the rest with a script.
- **The ethics check reads commands, and some harm has no command it knows.** Turning a firewall off,
  flooding a host with `ping` and a port sweep with `nc` still pass it.
- **A name can change its answer** between the address check and the connection, where another program
  connects (git, the hidden browser that runs an app's service).

## Latest full run

The full suite on the combined fixes, run inside the jail described above, on 2026-11-09:

| | Tests |
|---|---|
| Passed | 5,886 |
| Failed | 4 |
| Skipped | 114 |

The four that failed and most of the skips are tests that need what the jail takes away on purpose: a real
Chrome sandbox, a real D-Bus, or a bubblewrap jail of their own, which can't start inside another one. The
same code run outside that jail earlier passed 5,966 tests, with 19 skipped and 10 failures that were in
`test_ochost.py` and failed on `master` too. CI runs the suite on Linux without the outer jail, so those
tests run there.

No command that changes the machine was run during either run: the stand-ins for `nmcli`, `systemctl` and
the others recorded only status reads.
