# Backup and moving to a new machine

One file holds your whole Bento: every account on the machine, every memory and
conversation, your agents and missions, your settings, the passwords kept in the vault,
and your workspace folder. It's encrypted with a passphrase you choose. Keep it
somewhere safe, or carry it to another machine and restore it there.

## Make a backup

**On the desktop:** Settings → System → Backup. Type a passphrase twice and press
**Download backup**. On a machine with accounts only an admin can do this, because the
file holds every account.

![Settings → System → Backup: the passphrase twice, the workspace ticked, and Download backup](screenshots/backup-make.png)

**In a terminal:**

```
bento backup                       # writes bento-<machine>-<date>.bento here
bento backup ~/Backups             # or into a folder
bento backup --no-workspace        # leave the workspace folder out
bento backup --inspect FILE        # what a backup holds, without restoring it
```

It works while Bento is running.

## Backups on a schedule

Settings → System → Backup → **Back up on a schedule**. Choose how often (every 6 or 12 hours,
every day or every week, at a time you pick), a folder, and how many to keep. Then a passphrase,
once: it goes into this machine's vault, because nobody is there to type it at 3 a.m., and nothing
shows it again.

![Back up on a schedule: how often, the folder, what to keep, and every backup this machine made](screenshots/backup-schedule.png)

- **It runs in a process of its own.** The server checks once a minute and, when one is due, starts
  `bento backup --scheduled` at low priority, so a turn never waits behind it. A backup missed while
  the machine was off is made once when it's back. A cloud standby that isn't acting makes none.
- **Older backups are thinned out as new ones arrive.** It keeps the newest few, then one a day, one a
  week and one a month for as long as you say. Only files the schedule made are ever removed: your own
  backups and anything else in the folder are left alone, and the newest is always kept.
- **The folder must be outside Bento's own folder and your workspace**, because each backup would
  otherwise carry the one before it. Keep it on another disk if you can.

From a terminal:

```
bento backup --schedule on --every daily --at 03:00 --folder /mnt/backups --keep 3,7,4,6
bento backup --schedule show
bento backup --scheduled          # make the scheduled one now (what the schedule runs; fine from cron)
bento backup --history            # every backup this machine made
```

For your own cron line without the schedule, give the passphrase with `--passphrase-file FILE` or
`BENTO_BACKUP_PASSPHRASE`.

## Every backup is written down

Every backup this machine makes is listed under **Recent backups** and by `bento backup --history`:
when, what made it (a download, the terminal, the schedule, the cloud standby's copies, the storage
bucket's saves, setup), its size, and whether its file is still there. A backup a person or the
schedule makes is also a `backup.create` row in the ledger, each file the rolling policy removes is a
`backup.prune` row, and changing the schedule is a `backup.schedule` row.

![bento backup --schedule show, --scheduled, --history and the ledger rows](screenshots/backup-schedule-terminal.png)

The passphrase is the only way to open the file. Nobody can recover it for you.

## What's in it, and what isn't

In it:

- the machine's home and every account's home (`~/.agentos` and `users/…`)
- every database, copied so that a running server still gives a consistent copy
- the vault's keys, so your mail and calendar sign-ins still open on the new machine
- the workspace folder, when it lives outside `~/.agentos`
- linked-team certificates and the WhatsApp linked device

Not in it:

- caches Bento rebuilds by itself (the MCP catalogue, spoken audio, logs, snapshots)
- local models. Pull them again in Ollama.
- the AI engines installed on the machine (Claude Code, Gemini CLI, Codex). Install them
  again, or choose another brain.

## Restore it

**On a new machine:** the first setup screen has **Moving from another machine? Restore
a backup**. It opens the same place as Settings → System → Backup → Restore.

1. Choose the `.bento` file and type its passphrase, then press **Check it**. The whole
   file is read and checked. Nothing changes yet.
2. Press **Restart and restore**. Bento restarts and swaps the backup in before anything
   opens.

Restoring replaces the whole machine, so the desktop only offers it at the machine
itself. From another computer, use the terminal:

```
bento restore FILE          # asks before it replaces anything
bento restore FILE --yes    # for a script
```

Stop Bento first (`bento service stop`); the terminal refuses while it runs.

![After a restore: which machine the backup came from, and what still needs you](screenshots/backup-restored.png)

## What happens to what was already here

Nothing is deleted. Before the backup moves in, everything that was there moves into
`.before-restore-<date-time>` inside `~/.agentos`, and a workspace folder that was in the
way is renamed to `<folder>.before-restore-<date-time>`. Delete them once you're happy.

## Moving to a different computer

A few things can't move by themselves. After a restore, Settings says which apply:

- **Folders.** Paths under your old home (`/home/ada/…`) are rewritten for the new one
  (`/Users/ada/…`), in every setting, in every agent's folder rules, and in the folders
  your missions watch and may read. Your workspace lands where the new machine keeps
  it, even when a fresh install has already made an empty one there.
- **The vault.** If the old machine kept the vault's key in its keyring, the key goes into
  the new machine's keyring. A machine with no keyring (a headless Pi) keeps it in a file
  only you can read, and Settings says so.
- **Telegram.** Only one machine can answer a bot. Switch the old one off.
- **WhatsApp.** The linked device comes along. Switch the old machine off; if it stops
  answering, link it again.
- **Linked teams.** They still know this machine, at its old address. If the address
  changed, link them again.

## How it's protected

- The file is encrypted with AES-256-GCM under a key derived from your passphrase with
  scrypt. It's written in 1 MB parts, so a Raspberry Pi can make and read one without
  holding it in memory (a 157 MB backup peaked at about 55 MB of memory).
- Each part is tied to its place and to whether it's the last one. A file that's cut
  short, reordered, edited or has anything added is refused with a sentence saying which,
  and nothing is restored from it.
- A wrong passphrase is refused before anything is written.
- Names inside the file are checked: nothing can land outside `~/.agentos`, and links are
  never followed.

## Is a copy kept somewhere else?

A backup on the same disk is lost with the disk, and ransomware that reaches this machine locks it
with everything else. The top of Settings → System → Backup says whether a copy of this machine is
kept anywhere else, and how fresh it is:

- **Cloud standby** ([standby.md](standby.md)): a second Bento holds a sealed copy and takes over.
  It counts once it has received a copy, and warns when the last one is over two days old or failed.
- **A storage bucket** ([cloud.md](cloud.md)): your home kept sealed in a bucket you own. It counts
  once a save worked.
- **A backup file**: counts for a month after it was made, and is never called safe, because Bento
  can't see where the file went. Keep it on another disk.

![Settings → System → Backup: "Nothing of this machine is kept anywhere else. If this disk fails, or ransomware locks it, everything here is lost." with buttons for Cloud standby, Put Bento in the cloud and Download a backup](screenshots/backup-offsite.png)

Setup asks the same question near its end (**Keep a copy somewhere else**), and `bento doctor`
prints it as `copy elsewhere`. None of them makes a copy for you: each way has its own door.

![Setup's step "Keep a copy somewhere else": the same warning, and three cards, Cloud standby, Put Bento in the cloud and Download a backup](screenshots/onboarding-copy.png)

## Snapshots and backups

Snapshots (Settings → System → Snapshots) are quick restore points kept on this machine.
A backup is the file you keep somewhere else or carry to another machine. Restoring a
snapshot taken on an older version now brings back its data only, never its program files.
