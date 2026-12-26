#!/bin/sh
# Bento Box AI (AgentOS) — one command, from nothing to a machine that answers:
#
#   curl -fsSL https://raw.githubusercontent.com/contact9prime-lab/bento-ai-os/master/install.sh | sh
#
# NOTE: master, not main. Both branches exist on the remote; HEAD is master and
# main is stale, so a raw URL pointing at main 404s and the pipe silently
# installs nothing.
#
# Order matters here, and it is the order a person would use:
#   1. check the network FIRST. Every step below downloads something, and a
#      half-finished install caused by a captive portal or an unconfigured wifi
#      is far worse than being told to connect first — it leaves a repo with no
#      dependencies and a doctor that cannot explain why.
#   2. uv, the repo, the Python dependencies.
#   3. offer the session desktop's own dependencies, on Linux, with what each
#      one is for. AgentOS bundles none of them and asks before installing.
#   4. ask how this machine is to be REACHED, then the launcher and the
#      login/boot service — in that order, so the service comes up already bound
#      the way it was asked for. On a headless box the answer to that question is
#      the difference between an install you can look at and one you cannot.
#   5. START IT AND ASK IT A QUESTION. See "why step 5 exists" below.
#   6. leave it running, because on a server nobody logs into, "installed" has
#      to mean "listening".
#   7. doctor — last, so it reports on a machine that has actually run once.
#
# Flags:
#   --yes                     answer yes to every optional install
#   --passphrase=SECRET       also make it reachable from your network (binds
#                             0.0.0.0 and requires that passphrase to sign in).
#                             Without it, an install with a terminal ASKS; one
#                             with none stays on 127.0.0.1. --yes does not answer
#                             that question: an open port here is an open shell.
#   --bind=ADDR               which interface to listen on once reachable
#                             (default 0.0.0.0 — all of them). Needs --passphrase.
#   --port=N                  the port to answer on (default 8321). Saved to the
#                             config, so the boot service uses it too.
#   --lite                    footprint profile for a small machine (a Pi): the MCP
#                             catalogue is fetched while you search and deleted
#                             when you stop, and telemetry is kept 7 days rather
#                             than 30. `bento profile` shows or changes it later.
#   --enroll=KEY              this machine is set up by the Bento that leads your
#                             community: it carries that community's enrolment key
#                             (`bento pool key` there) and is set up the moment the
#                             leader hears it. Same as bento-enroll.txt on a Pi's SD card.
#   --wait                    wait to be set up by another Bento on this network,
#                             showing a code to type there (a fresh Pi does this anyway)
#   --zero                    a Zero: Light mode, no questions, its work run by the hub
#                             that sets it up (agentos/zero.py). The hub prints the whole
#                             line: Settings → Team & Communications, or `bento pool zero`.
#   --hub=ADDR[,ADDR]         the hub's addresses: this machine announces itself to them
#                             as well as on its own network (Tailscale has no broadcast)
#   --tailscale-key=KEY       install Tailscale and join the tailnet with this auth key
#                             (or TS_AUTHKEY, which keeps it off the command line, as
#                             AGENTOS_ENROLL or --enroll-file=FILE do for the enrolment key).
#                             Nothing keeps it after the join.
#   --screen                  open Bento on this machine's own screen when it starts: the
#                             Office, full screen, listening (`bento screen on`). On a machine
#                             with no desktop it installs cage and Chromium to draw it.
#   --no-service              do not install the launcher/login service (containers, CI)
#   --no-browser              do not download Bento's own browser (Chromium, about 170 MB)
#   --no-verify               skip the "prove it works" step
#
# NOTE ON PASSING FLAGS THROUGH curl: `curl … | sh --port=80` passes the flag to
# `sh`, not to this script, and sh rejects it. The pipe gives the script no argv of
# its own, so there has to be a `-s --` to say "the rest is for the script":
#
#   curl -fsSL <url> | sh -s -- --passphrase='<something long>' --bind=0.0.0.0 --port=80
#
# This is the single most common way the flags below are lost, and the error it
# produces names sh rather than AgentOS.
set -e

# The real, public, MIT-licensed repository — over HTTPS, which needs no
# credentials for a public repo.
#
# This was `https://github.com/YOUR_ORG/agentic-os.git`, a placeholder nobody
# filled in, and the way it failed is worth remembering: git did not say "no
# such repository". GitHub cannot admit a repo is missing without confirming to
# an anonymous caller that it is missing — that would leak the existence of
# private repos — so it answers a 404 the same way it answers a private repo,
# by asking who you are. The prompt for a GitHub username and password was
# therefore not a sign that the install needed a login. It was the only symptom
# a wrong URL is allowed to have.
#
# (And the password could never have worked: GitHub removed password auth for
# git over HTTPS in August 2021. Anyone who typed one got "Support for password
# authentication was removed", which points at credentials — the one thing that
# was never the problem.)
REPO="${AGENTOS_REPO:-https://github.com/contact9prime-lab/bento-ai-os.git}"
DIR="${AGENTOS_DIR:-$HOME/.local/src/agentic-os}"
ASSUME_YES="${AGENTOS_YES:-}"
VERIFY=1
# Install the launcher, the login item and the boot service. Off is for the places
# that have their own supervisor and must not gain a second one: containers, CI,
# and testing this script — on macOS `launchctl bootstrap` registers into the real
# GUI session no matter what HOME says, so a "sandboxed" run without this takes
# over the port of the machine it was only meant to be tested on.
SERVICE=1
PROBE_PORT="${AGENTOS_PROBE_PORT:-8399}"

# Reachable from other machines, decided here rather than discovered later.
# 127.0.0.1 is the right default — the agent has a real shell, so an open port is an
# open shell — but on a server you SSH'd into, loopback means "reachable by nothing",
# and the way to change it (`bento remote --on`) is a sentence at the end that scrolls
# past. Giving it a passphrase up front is the same decision, made where it is useful.
PASSPHRASE="${AGENTOS_PASSPHRASE:-}"
# Which interface and which port, decided here rather than discovered later. BIND is
# only honoured together with a passphrase — see step 3c; that coupling is the whole
# security argument and this script must not be the place it is loosened.
BIND="${AGENTOS_BIND:-}"
PORT_WANTED="${AGENTOS_PORT:-}"
# Light mode, decided here rather than discovered after the first SD card fills.
# Empty means "let the machine decide" — the profile resolves from RAM on first
# run and writes down what it chose.
PROFILE="${AGENTOS_PROFILE:-}"
# Set up by another Bento (provision.py): a key to carry, or just "wait and show a code".
# A key arrives in the environment or in a file, so that it is on no command line `ps` can show.
ENROLL="${AGENTOS_ENROLL:-}"
unset AGENTOS_ENROLL
WAIT_SETUP=""
# A Zero (zero.py): set up by the hub with its standard profile, nobody at it.
ZERO=""
NO_BROWSER=""
HUBS="${AGENTOS_HUBS:-}"
TS_KEY="${TS_AUTHKEY:-}"
unset TS_AUTHKEY
# Open Bento on this machine's screen at start (screen.py): asked for by name, never assumed.
SCREEN=""
PISCREEN=""

for a in "$@"; do
  case "$a" in
    --yes|-y) ASSUME_YES=1 ;;
    --no-verify) VERIFY=0 ;;
    --no-service) SERVICE=0 ;;
    --no-browser) NO_BROWSER=1 ;;
    --passphrase=*) PASSPHRASE="${a#--passphrase=}" ;;
    --bind=*) BIND="${a#--bind=}" ;;
    --port=*) PORT_WANTED="${a#--port=}" ;;
    --lite) PROFILE=lite ;;
    --full) PROFILE=full ;;
    --enroll=*) ENROLL="${a#--enroll=}" ;;
    --enroll-file=*)
      ENROLL_FILE="${a#--enroll-file=}"
      ENROLL=$(cat "$ENROLL_FILE" 2>/dev/null || true)
      rm -f "$ENROLL_FILE" ;;
    --wait) WAIT_SETUP=1 ;;
    --zero) ZERO=1; PROFILE=lite ;;
    --hub=*) HUBS="${a#--hub=}" ;;
    --tailscale-key=*) TS_KEY="${a#--tailscale-key=}" ;;
    --screen) SCREEN=1 ;;
    -h|--help) sed -n '2,68p' "$0"; exit 0 ;;
    -*) printf 'unknown flag: %s  (try --help)\n' "$a" >&2; exit 2 ;;
  esac
done

if [ -n "$SCREEN" ] && [ "$(uname -s)" = Linux ] && [ "$(tty 2>/dev/null)" != /dev/tty1 ]; then
  PISCREEN_BIN=$(command -v chromium || command -v chromium-browser || true)
  if systemctl is-active -q display-manager 2>/dev/null; then
    if [ -n "$PISCREEN_BIN" ] && [ -d "/run/user/$(id -u)" ]; then PISCREEN=page
    elif command -v notify-send >/dev/null 2>&1; then PISCREEN=notify; fi
  elif [ -w /dev/tty1 ] || { [ -e /dev/tty1 ] && sudo -n true 2>/dev/null; }; then
    PISCREEN=tty
    # big letters, for a screen across a room (the console font, until Bento takes it over)
    for f in /usr/share/consolefonts/Uni3-TerminusBold32x16.psf.gz /usr/share/consolefonts/Lat15-TerminusBold32x16.psf.gz; do
      [ -f "$f" ] && { setfont -C /dev/tty1 "$f" >/dev/null 2>&1 || sudo -n setfont -C /dev/tty1 "$f" >/dev/null 2>&1 || true; break; }
    done
  fi
fi

case "$PORT_WANTED" in
  ''|*[!0-9]*) [ -z "$PORT_WANTED" ] || { echo "--port must be a number" >&2; exit 2; } ;;
esac

# The PATH we INHERITED, before this script widens its own — captured here, at the
# top, because it is the only honest answer to "will `bento` be found in the user's
# next terminal?" and it is destroyed a hundred lines below.
#
# This is the bug that made a successful install print instructions nobody could
# follow. Step 2 prepends $HOME/.local/bin unconditionally so that `uv` can be run
# from here; the later "is $BIN on PATH?" test then examined that widened copy,
# always matched, and skipped writing the PATH line to the user's shell rc. The
# install said "installed the 'bento' command", the last lines said `bento tui`,
# and a new terminal said `bento: command not found` — with nothing anywhere
# admitting why. On Linux it is the normal case rather than an edge one: a GUI
# terminal tab is a NON-login shell, so it reads .bashrc and never .profile, and
# Ubuntu's stock ~/.local/bin snippet lives in .profile and is conditional on the
# directory already existing when the shell started — which, on a first install,
# it did not.
ORIG_PATH="$PATH"
# Set when a shell rc had to be edited, and printed as a required step at the end.
SOURCE_ME=""
# Set when this install actually opened the port, so the last lines can name the
# address that will work rather than the one that happens to be loopback.
REMOTE_ON=""
# ...and who signs in there, when the answer is a person rather than a secret.
REMOTE_WHO=""

say()  { printf '\033[36m▲ %s\033[0m\n' "$*"; screen_show "Installing Bento" "$*"; }
warn() { printf '\033[33m!  %s\033[0m\n' "$*"; }
ok()   { printf '\033[32m✓ %s\033[0m\n' "$*"; }
die()  { printf '\033[31m✗  %s\033[0m\n' "$*" >&2; screen_stopped "$*"; exit 1; }

# The machine's OWN screen while it installs, when it was asked to open Bento there
# (--screen). Installed from another machine's Install form, a Pi on a TV sat showing its
# desktop for fifteen minutes with nothing saying anything was happening. Three roads,
# read from the machine:
#   page     a desktop with Chromium (Raspberry Pi OS with desktop): a full-screen page
#            that shows each step and, once Bento answers, becomes Bento itself.
#   tty      no desktop: the words on the console, tty1 (the user's own, or through
#            passwordless sudo).
#   notify   a desktop without Chromium: one notification each step replaces.
# None is tried when this script runs ON that console. PISCREEN is decided after the flags
# (above); setting it again here wiped that, and no Pi showed its install.
PISCREEN_DIR="$HOME/.cache/bento-install"
html_esc() { printf '%s' "$1" | sed 's/&/\&amp;/g; s/</\&lt;/g; s/>/\&gt;/g'; }
screen_page() {   # screen_page HEADLINE LINE FOOT [URL to go to]
  mkdir -p "$PISCREEN_DIR" 2>/dev/null || return 0
  case "$4" in
    '') refresh="3"; spin='<i class="s"></i>' ;;
    stop) refresh="3"; spin="" ;;          # still re-read: a second try writes over it
    *) refresh="6;url=$4"; spin="" ;;      # done: the page becomes Bento
  esac
  cat >"$PISCREEN_DIR/index.tmp" <<PAGE
<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="$refresh"><title>Bento</title>
<style>html,body{margin:0;height:100%;background:#0b0d17;color:#e8e8f0;font-family:system-ui,sans-serif;cursor:none}
main{height:100%;display:flex;flex-direction:column;justify-content:center;padding:0 9vw;box-sizing:border-box}
.b{font-size:3vw;font-weight:700;color:#8b7cff;letter-spacing:.04em}h1{font-size:5.4vw;margin:2vh 0;display:flex;align-items:center;gap:2.4vw}
p{font-size:2.6vw;margin:0 0 5vh;color:#c8c8d8;max-width:80vw}small{font-size:1.8vw;color:#7d7f95}
.s{width:4vw;height:4vw;border-radius:50%;border:.5vw solid #2c2d4a;border-top-color:#8b7cff;animation:r 1s linear infinite}
@keyframes r{to{transform:rotate(360deg)}}</style>
<main><div class="b">Bento</div><h1>$spin$(html_esc "$1")</h1><p>$(html_esc "$2")</p><small>$(html_esc "$3")</small></main>
PAGE
  mv "$PISCREEN_DIR/index.tmp" "$PISCREEN_DIR/index.html" 2>/dev/null || true
  # the first page opens the browser; later ones are picked up by its refresh
  if [ ! -s "$PISCREEN_DIR/pid" ] || ! kill -0 "$(cat "$PISCREEN_DIR/pid" 2>/dev/null)" 2>/dev/null; then
    rt="/run/user/$(id -u)"
    # Chromium picks X11 on its own and exits on a Wayland desktop (labwc, Raspberry Pi OS
    # since bookworm) with "Missing X server": found on a Pi 3 B+.
    if [ -S "$rt/wayland-0" ]; then set -- env XDG_RUNTIME_DIR="$rt" WAYLAND_DISPLAY=wayland-0 "$PISCREEN_BIN" --ozone-platform=wayland
    else set -- env XDG_RUNTIME_DIR="$rt" DISPLAY=:0 "$PISCREEN_BIN"; fi
    setsid "$@" --kiosk --noerrdialogs --disable-infobars --no-first-run \
      --password-store=basic --user-data-dir="$PISCREEN_DIR/browser" "file://$PISCREEN_DIR/index.html" \
      >/dev/null 2>&1 </dev/null &
    echo $! >"$PISCREEN_DIR/pid"
  fi
}
# A failed install leaves its reason up for five minutes, then gives the screen back: a
# full-screen window on a Pi with no keyboard would otherwise stay until someone pulled the plug.
screen_stopped() {
  screen_show "The install stopped" "$1" "The machine that started it says what to do." stop
  if [ "$PISCREEN" = page ] && [ -s "$PISCREEN_DIR/pid" ]; then
    setsid sh -c "sleep 300; kill $(cat "$PISCREEN_DIR/pid") 2>/dev/null" >/dev/null 2>&1 </dev/null &
  fi
}
screen_show() {   # screen_show HEADLINE LINE [FOOT] [URL]
  foot="${3-Leave it on. This takes a while on a Pi.}"
  case "$PISCREEN" in
    page) screen_page "$1" "$2" "$foot" "$4" ;;
    tty)
      { printf '\033[2J\033[H\033[?25l\n\n\n'
        printf '    \033[1;36mBento\033[0m\n\n'
        printf '    \033[1m%s\033[0m\n\n' "$1"
        printf '    %s\n\n' "$2"
        printf '    \033[2m%s\033[0m\n' "$foot"
      } | { if [ -w /dev/tty1 ]; then cat >/dev/tty1; else sudo -n tee /dev/tty1 >/dev/null; fi; } 2>/dev/null || true ;;
    notify)
      DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/$(id -u)/bus" \
        notify-send -a Bento -h string:x-canonical-private-synchronous:bento-install "$1" "$2" \
        >/dev/null 2>&1 || true ;;
  esac
}

# Anything that is missing but not fatal is collected and printed ONCE at the
# end. A warning in the middle of a five-minute install scrolls past unread, and
# "it installed fine" followed by a broken feature is the failure this whole
# script is trying to avoid.
GAPS=""
gap() { GAPS="$GAPS
  · $*"; }

# Is there a person here to answer?
#
# `[ -t 0 ]` is the wrong test for THIS script, and it is wrong on the one path
# everybody uses. The documented install is `curl … | sh`, so stdin is the pipe,
# not a terminal — every question below was therefore answered "no" without ever
# being asked, on a script whose whole design is to ask before it changes
# anything. The terminal to talk to is /dev/tty, which the reads already used;
# this is the test agreeing with them. Opening it fails with no controlling
# terminal (a systemd unit, a docker build, CI), which is exactly the case that
# must never block on a prompt.
INTERACTIVE=""
if [ -t 0 ]; then
  INTERACTIVE=1
elif [ -c /dev/tty ] && (: </dev/tty) 2>/dev/null; then
  INTERACTIVE=1
fi
# A Zero is zero-touch: every question takes its safe default (no optional extras, the
# desktop page stays on this machine), so a pasted line never stops to wait for somebody.
[ -n "$ZERO" ] && INTERACTIVE=""

ask() {   # ask "question" -> 0 for yes. Non-interactive installs answer no.
  [ -n "$ASSUME_YES" ] && return 0
  [ -n "$INTERACTIVE" ] || return 1
  printf '\033[36m?  %s [y/N] \033[0m' "$1"
  read -r a </dev/tty 2>/dev/null || return 1
  case "$a" in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}

# The same, where Enter is yes: for the one extra worth having, asked about by name.
ask_yes() {
  [ -n "$ASSUME_YES" ] && return 0
  [ -n "$INTERACTIVE" ] || return 1
  printf '\033[36m?  %s [Y/n] \033[0m' "$1"
  read -r a </dev/tty 2>/dev/null || return 1
  case "$a" in ''|y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}

# A question `--yes` does NOT answer, and the only one in this script.
#
# "answer yes to every optional install" is consent to install THINGS. Opening a
# port on this OS is not an install: the agent behind it has a real shell, so it
# is consent to hand that shell to whatever can reach the machine. A flag that was
# typed to skip package prompts must not be able to reach that decision, which is
# also why there is no `--remote` flag — the only way in is `--passphrase`, where
# the person picking the secret is the person deciding.
ask_deliberate() {
  [ -n "$INTERACTIVE" ] || return 1
  printf '\033[36m?  %s [y/N] \033[0m' "$1"
  read -r a </dev/tty 2>/dev/null || return 1
  case "$a" in y|Y|yes|YES) return 0 ;; *) return 1 ;; esac
}

# A question with a typed answer rather than y/n. Same terminal, same rule about
# there being somebody at it: with nobody there ANSWER is the default and nothing
# blocks.
ask_line() {
  ANSWER="$2"
  [ -n "$INTERACTIVE" ] || return 0
  printf '\033[36m?  %s [%s]: \033[0m' "$1" "$2"
  if read -r _line </dev/tty 2>/dev/null; then
    [ -n "$_line" ] && ANSWER="$_line"
  fi
}

# A secret, read without echoing it into the scrollback of a shared terminal.
# `stty` is not always there (a stripped container); showing the characters is a
# worse outcome than refusing to ask, but only slightly — and refusing would mean
# a machine that cannot be reached from anywhere, so it asks anyway and says so.
ask_secret() {
  _s_prompt="$1"
  printf '\033[36m?  %s\033[0m ' "$_s_prompt"
  if command -v stty >/dev/null 2>&1 && stty -echo </dev/tty 2>/dev/null; then
    read -r SECRET </dev/tty 2>/dev/null || SECRET=""
    stty echo </dev/tty 2>/dev/null || true
    echo
  else
    printf '(typed in the clear) '
    read -r SECRET </dev/tty 2>/dev/null || SECRET=""
  fi
}

# ---------------------------------------------------------------------------
# 0. is this script the right one for this machine?
#
# Ahead of the network check, because it is the one question that costs nothing
# to ask and can save a download that was never going to help. It is deliberately
# a coarse `uname` test and nothing more: the REAL capability detection is
# osdetect, and that cannot run until the dependencies are installed. This is
# only "does a POSIX install make sense here at all".
# ---------------------------------------------------------------------------
case "$(uname -s)" in
  Linux|Darwin) ;;
  MINGW*|MSYS*|CYGWIN*)
    warn "this looks like Windows under a POSIX shell."
    echo "   Bento has a native Windows installer — it sets up the service and"
    echo "   the Start-menu entry, which this script cannot do from here:"
    echo "     https://github.com/contact9prime-lab/bento-ai-os/releases"
    die "wrong installer for this machine" ;;
  *)
    warn "unrecognised system: $(uname -s). Continuing, but only the browser"
    warn "desktop and the TUI are likely to work." ;;
esac

# ---------------------------------------------------------------------------
# 1. the network, before anything that needs it
# ---------------------------------------------------------------------------
say "checking the network"
net_ok=""
# Ask about the hosts this install ACTUALLY uses, not two homepages. The list was
# `astral.sh github.com`, and it had three faults that only appear on somebody
# else's network:
#
#   · it asked astral.sh even when uv was already installed. That host exists to
#     INSTALL uv, and step 2 below skips the download when uv is present — so the
#     one probe that could veto the install was for something we did not need.
#   · it asked github.com's HOMEPAGE rather than the git endpoint it clones from,
#     so the probe and the operation it stands in for were different requests to
#     different services.
#   · it never asked PyPI, which `uv sync` genuinely cannot proceed without.
#
# And `curl -f` fails on any 4xx, so anything that answers a bare GET with 403 —
# a corporate proxy, a CI network policy, a captive portal — made this abort an
# install that would have worked, under a message telling the user to check their
# wifi. Wrong diagnosis, and the one it hands out is unfalsifiable from where the
# user is standing.
probes="https://api.github.com https://pypi.org"
command -v uv >/dev/null 2>&1 || probes="https://astral.sh $probes"
# Twice, a few seconds apart: a Pi's Wi-Fi drops for a moment, and one miss stopped an
# install on the owner's Pi whose internet was back by the time anybody looked.
for try in 1 2; do
  for probe in $probes; do
    if curl -fsS -m 12 -o /dev/null "$probe" 2>/dev/null; then net_ok=1; break; fi
  done
  [ -n "$net_ok" ] && break
  [ "$try" = 1 ] && sleep 8
done
# A reachable git remote is proof by itself, and it is the only probe that tests
# the URL actually about to be cloned — so an AGENTOS_REPO override is checked
# rather than assumed. GIT_TERMINAL_PROMPT=0 because a repo git cannot see is a
# CREDENTIAL PROMPT, not an error (the note at the top of this file is the whole
# story), and a prompt here would hang an unattended install forever.
# Finding git on the PATH is not enough on a Mac: a new Mac has /usr/bin/git, and it is a stub that asks
# for Apple's Command Line Tools and fails ("xcrun: error: invalid active developer path"). Every
# clone then "broke" three times with no reason given, on a network that was fine. git has to RUN.
git_runs() { git --version >/dev/null 2>&1; }
if [ -z "$net_ok" ] && git_runs; then
  GIT_TERMINAL_PROMPT=0 git ls-remote --heads "$REPO" >/dev/null 2>&1 && net_ok=1
fi

if [ -z "$net_ok" ]; then
  warn "no internet connection — everything below needs one."
  # On a headless Pi this is nearly always wifi that has never been configured,
  # so offer the tool rather than just reporting the problem.
  on_wifi=""
  command -v nmcli >/dev/null 2>&1 && \
    on_wifi=$(nmcli -t -f TYPE,STATE,CONNECTION device 2>/dev/null | awk -F: '$1=="wifi" && $2=="connected" {print $3; exit}')
  if [ -n "$on_wifi" ]; then
    # connected, and still nothing answered: telling them to connect would be wrong
    echo "   It is on Wi-Fi ($on_wifi), but nothing on the internet answered."
    echo "   A weak signal drops out for a moment; try the install again."
  elif command -v nmcli >/dev/null 2>&1; then
    echo "   Wi-Fi networks in range:"
    nmcli -t -f SSID,SIGNAL,SECURITY device wifi list 2>/dev/null \
      | awk -F: 'NF && $1!="" {printf "     %-32s %s%%  %s\n", $1, $2, $3}' | head -12 || true
    echo
    echo "   Connect with:"
    echo "     nmcli device wifi connect 'YOUR-SSID' password 'YOUR-PASSWORD'"
  elif [ -f /etc/wpa_supplicant/wpa_supplicant.conf ] || command -v raspi-config >/dev/null 2>&1; then
    echo "   On Raspberry Pi OS:  sudo raspi-config  →  System Options → Wireless LAN"
  else
    echo "   Connect this machine to the network, then run this installer again."
  fi
  die "stopping before a half-finished install"
fi
ok "network is up"

if ! git_runs; then
  # macOS has git behind the Command Line Tools, and the prompt is Apple's own. Somebody at a
  # terminal is waited for: they click Install and this carries on. `xcode-select -p` is what is
  # polled, because running the stub git again can open Apple's window a second time.
  if [ "$(uname -s)" = "Darwin" ]; then
    warn "git isn't ready yet. macOS installs it with Apple's Command Line Tools."
    xcode-select --install >/dev/null 2>&1 || true
    if [ -n "$INTERACTIVE" ]; then
      say "a macOS window asks to install the Command Line Tools. Click Install; this carries on when it's done"
      _waited=0
      until _dev="$(xcode-select -p 2>/dev/null)" && [ -x "$_dev/usr/bin/git" ] && git_runs; do
        [ "$_waited" -ge 3600 ] && die "the Command Line Tools still aren't installed. Finish the macOS install, then run this line again"
        sleep 10; _waited=$((_waited + 10))
      done
      ok "git is ready"
    else
      die "accept the macOS install prompt, wait for it to finish, then run this line again"
    fi
  else
    die "git is required. Install it first (sudo apt install git), then run this line again"
  fi
fi

# ---------------------------------------------------------------------------
# 2. uv, the repo, the dependencies
#
# uv brings its own Python, which is why this script never asks the user to
# install one: `uv sync` downloads a matching interpreter if the machine has
# nothing suitable. That is the whole reason uv is the bootstrap here.
# ---------------------------------------------------------------------------
if ! command -v uv >/dev/null 2>&1; then
  say "getting uv, which brings Python"
  # Downloaded first, run second: piped straight into sh, a refused download was an empty script
  # that "worked", and the next line blamed the PATH of a uv that had never arrived.
  UVGET="$(mktemp "${TMPDIR:-/tmp}/bento-uv.XXXXXX")"
  if ! curl -fsSL https://astral.sh/uv/install.sh -o "$UVGET"; then
    rm -f "$UVGET"
    die "uv couldn't be downloaded from astral.sh, so nothing was installed.
   A proxy, a firewall or a filter may be in the way. Install uv another way (pipx install uv,
   brew install uv, or your package manager), then run this line again."
  fi
  sh "$UVGET" >"$UVGET.log" 2>&1 || { cat "$UVGET.log"; rm -f "$UVGET" "$UVGET.log"; die "uv didn't install. Its own words are above."; }
  rm -f "$UVGET" "$UVGET.log"
fi
# Both locations, because the installer's choice has changed across versions and
# a PATH that is missing it turns every command below into "uv: not found".
PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
export PATH
command -v uv >/dev/null 2>&1 || die "uv installed, but this terminal can't find it. Open a new terminal and run this line again"

# A directory is only an install if the SOURCE is in it. `[ -d "$DIR/.git" ]` was
# the test, and a `.git` with nothing beside it is exactly what an interrupted or
# failed clone leaves behind — after which every later run took the "update" path,
# failed to pull (a warning, not an error), and ran `uv sync` in a directory with
# no pyproject.toml. The message the user then got was uv's:
#
#   error: No `pyproject.toml` found in current directory or any parent directory
#
# which names neither the broken clone nor the way out of it. Once a machine got
# into that state it never left, because the thing that would fix it — cloning —
# was the branch it could no longer reach.
repo_ok() { [ -f "$1/pyproject.toml" ] && grep -q '"agentos' "$1/pyproject.toml" 2>/dev/null; }

# 32-bit Raspberry Pi OS is deprecated (agentos/oldpi.py says the same in Python). The width is
# the USERLAND's: 32-bit Pi OS on a Pi 4 boots a 64-bit kernel, so `uname -m` says aarch64 while
# every wheel it needs is armv7. On Bullseye or newer it installs this version, after saying so.
# Below glibc 2.31 (Buster) this version can't install: cryptography 50, the security fix, has no
# wheel there. 0.99.0 is the last version that ran on it, offered only to somebody at a terminal,
# because it carries a known vulnerability (--yes can't answer it).
OLDPI_LEGACY=""
OLDPI_COMMIT="0eb62c88f0f859a999c762263fcac1dac3e70209"     # 0.99.0 (oldpi.LAST_OLD)
case "$(uname -m)" in arm*|aarch64) _arm=1 ;; *) _arm="" ;; esac
if [ -n "$_arm" ] && [ "$(getconf LONG_BIT 2>/dev/null)" = 32 ]; then
  _og="$(ldd --version 2>/dev/null | head -1 | grep -oE '[0-9]+\.[0-9]+' | tail -1)"
  _ogmaj="${_og%%.*}"; _ogmin="$(printf '%s' "${_og#*.}" | tr -cd '0-9')"
  [ -z "$_ogmin" ] && _ogmin=0
  if [ "$_ogmaj" = 2 ] && [ "$_ogmin" -lt 31 ] 2>/dev/null; then
    warn "This Pi's operating system is older than Raspberry Pi OS Bullseye (glibc $_og), so this version"
    warn "of Bento can't install here: its security fix needs glibc 2.31. 0.99.0 is the last version that"
    warn "runs on it, and it has a known vulnerability in one of its packages and gets no updates."
    if ask_deliberate "Install 0.99.0 anyway?"; then
      OLDPI_LEGACY=1
    else
      die "Nothing was installed. Put 64-bit Raspberry Pi OS Bookworm on this Pi (Raspberry Pi Imager), then run this line again."
    fi
  else
    warn "32-bit Raspberry Pi OS is deprecated. Bento runs here today, but a future version may not."
    warn "64-bit Raspberry Pi OS is recommended on a Pi 3, 4, 5 or Zero 2 W."
    if [ -n "$INTERACTIVE" ] && [ -z "$ASSUME_YES" ]; then
      ask "Continue on 32-bit?" || die "Nothing was installed. Put 64-bit Raspberry Pi OS on this Pi, then run this line again."
    fi
  fi
fi

if [ -d "$DIR/.git" ] && repo_ok "$DIR"; then
  say "updating Bento in $DIR"
  # uv.lock and the UI bundle are generated (updates.DERIVED), and a run on this
  # machine can rewrite the lock: an older uv, or the piwheels index below. A
  # rewritten lock makes `git pull` refuse, and the install then went on with the
  # OLD lock. Found on a Buster Pi: the new installer said cryptography was locked
  # to 46.0.3 while the copy still held 49.0.0 and compiled it. `bento update`
  # resets the same two files before it pulls (updates.restore_derived).
  for _f in uv.lock agentos/ui/index.html; do
    if ! git -C "$DIR" diff --quiet -- "$_f" 2>/dev/null; then
      git -C "$DIR" checkout -- "$_f" 2>/dev/null && say "reset $_f to the released copy (it is generated)"
    fi
  done
  # A failed pull is survivable — local edits, a detached HEAD, no upstream — and
  # the checkout is known good, so keep going with what is there.
  git -C "$DIR" pull --ff-only || warn "could not fast-forward — keeping what is there"
else
  if [ -e "$DIR" ]; then
    if [ -z "$(ls -A "$DIR" 2>/dev/null)" ]; then
      rmdir "$DIR" 2>/dev/null || true
    else
      # Moved, never deleted: it is somebody's directory and it may hold work.
      broken="$DIR.broken.$(date +%s 2>/dev/null || echo old)"
      warn "$DIR exists but is not a usable Bento checkout"
      warn "moving it to $broken and cloning fresh"
      mv "$DIR" "$broken" || die "could not move $DIR aside — remove it and run this again"
    fi
  fi
  say "cloning Bento into $DIR"
  mkdir -p "$(dirname "$DIR")"
  # Without the docs' screenshots, and without old copies of any file: those are 190 of the
  # 205 MB a full clone fetches, and nothing the program shows reads them (the Docs app draws
  # no pictures; they are for GitHub). A Pi on Wi-Fi stalled at 86 MB of a full clone; this
  # is about 14 MB. Later files arrive on `git pull` as usual. A git too old for a partial
  # clone (before 2.25) gets the full one.
  # git's own words go to a file, so a failure says WHY ("clone failed" alone was all a
  # person installing from the hub ever saw, with git's reason scrolled into stderr).
  clone_err="${TMPDIR:-/tmp}/bento-clone.$$"
  # The reason is the last line naming an error ANYWHERE in it ("xcrun: error: …" is not "error: …"),
  # else git's last line: a failure is never reported with no reason at all.
  clone_why() { { grep -iE '(^|: )(fatal|error)' "$clone_err" || grep -v '^[[:space:]]*$' "$clone_err"; } 2>/dev/null | tail -n 1 | cut -c1-200; }
  # Three tries at the small clone, a pause between them, each failure said. It used to fall
  # straight back to the full 205 MB clone on any failure: on a Pi 3 on weak Wi-Fi the small
  # one broke once and the big one then broke too ("fetch-pack: invalid index-pack output").
  # The full clone is only for a git that cannot do a partial one at all.
  cloned=""
  for try in 1 2 3; do
    : > "$clone_err"
    if git clone --filter=blob:none --no-checkout "$REPO" "$DIR" 2>"$clone_err" \
       && git -C "$DIR" sparse-checkout set --no-cone '/*' '!/docs/screenshots/' 2>>"$clone_err" \
       && git -C "$DIR" checkout -q 2>>"$clone_err" && repo_ok "$DIR"; then
      cloned=1; break
    fi
    rm -rf "$DIR"
    why=$(clone_why)
    grep -qiE "filter|unknown option|sparse-checkout" "$clone_err" && ! grep -qiE "^fatal: (unable to access|early EOF|fetch-pack)" "$clone_err" && break
    [ "$try" -lt 3 ] && { warn "the download broke${why:+ ($why)}; trying again ($((try + 1)) of 3)"; sleep $((try * 10)); }
  done
  if [ -n "$cloned" ]; then
    ok "fetched without the docs' screenshots (they are on GitHub)"
  elif grep -qiE "filter|unknown option|sparse-checkout" "$clone_err" && ! grep -qiE "^fatal: (unable to access|early EOF|fetch-pack)" "$clone_err"; then
    # a git too old for a partial clone: the whole thing, once
    if ! git clone "$REPO" "$DIR" 2>>"$clone_err"; then
      why=$(clone_why)
      rm -f "$clone_err"
      die "clone failed${why:+ ($why)}. Check its network and try again"
    fi
  else
    why=$(clone_why)
    rm -f "$clone_err"
    die "the download broke three times${why:+ ($why)}. A weak Wi-Fi signal or a power supply that's too small does this; try again"
  fi
  rm -f "$clone_err"
fi

repo_ok "$DIR" || die "no Bento source in $DIR after cloning — remove it and run this again"
if [ -n "$OLDPI_LEGACY" ]; then
  # a branch of its own, so `bento update` (which tracks master) refuses to move it without asking
  git -C "$DIR" checkout -q -B buster-0.99.0 "$OLDPI_COMMIT" \
    || die "could not check out 0.99.0 in $DIR. Check its network and run this again"
  warn "installing 0.99.0 on the branch buster-0.99.0. Updates won't move it; a newer Bento needs a newer OS."
fi
cd "$DIR"

# The build toolchain a source compile needs, and the ladder to install it.
#
# On x86-64 and 64-bit ARM (aarch64) every dependency here ships a wheel, so
# `uv sync` never touches a compiler. But 32-bit Raspberry Pi OS (armv7/armv6)
# has NO wheel for cffi — pulled in by cryptography, pulled in by the MCP SDK —
# so pip builds it from source and stops with "you likely need to install
# ffi.h". This is not the drifting runtime-component apt block that used to live
# below: it is the small, stable set of headers and compilers that building any
# native Python package requires, and naming it is the difference between a
# five-word fix and an afternoon.
#
# The ladder is the one this project keeps everywhere: passwordless sudo →
# a sudo prompt → hand back the exact command. Never a silent system change.
APT_BUILD_DEPS="build-essential python3-dev libffi-dev libssl-dev pkg-config"
UVSYNC_LOG="${TMPDIR:-/tmp}/agentos-uvsync.$$.log"

# Install the build headers/compilers, by the ladder this project keeps
# everywhere: passwordless sudo → a sudo prompt → the caller hands back the
# command. Returns 0 only if they are now installed. POSIX sh, no `local`.
ensure_build_deps() {
  command -v apt-get >/dev/null 2>&1 || return 1        # not Debian/Pi OS
  say "installing the build tools those packages need: $APT_BUILD_DEPS"
  if [ "$(id -u)" = 0 ]; then
    apt-get update >/dev/null 2>&1
    apt-get install -y $APT_BUILD_DEPS && return 0
  elif command -v sudo >/dev/null 2>&1; then
    if sudo -n true 2>/dev/null; then
      sudo apt-get update >/dev/null 2>&1
      sudo apt-get install -y $APT_BUILD_DEPS && return 0
    elif [ -n "$ZERO" ] || ask "install the build tools with sudo (you may be asked for your password)?"; then
      sudo apt-get update >/dev/null 2>&1
      sudo apt-get install -y $APT_BUILD_DEPS && return 0
    fi
  fi
  return 1
}

# 32-bit Raspberry Pi (armv6l/armv7l) has NO wheel on PyPI for cffi, cryptography
# or pydantic-core, so uv compiles them from source: minutes of 100% CPU that look
# exactly like a hang and, on a small Pi, can thrash into an OOM kill. piwheels.org
# is the Raspberry Pi project's own wheelhouse of precisely these packages built
# for ARM; pip on Pi OS uses it by default, but uv does not, so it is pointed at it
# here. `unsafe-best-match` is the documented way to let a supplemental index
# satisfy a wheel PyPI only has as an sdist — safe BECAUSE it is added only on
# 32-bit ARM, where PyPI has no wheel to be confused with and piwheels is the
# canonical source for one. If piwheels is unreachable, uv falls back to the PyPI
# sdist and the compile path below still applies, so this only ever helps.
UV_PI_ARGS=""
# the userland's machine: a 32-bit Pi OS on a 64-bit kernel reports aarch64 but needs armv7 wheels
MACH="$(uname -m)"
[ "$MACH" = aarch64 ] && [ "$(getconf LONG_BIT 2>/dev/null)" = 32 ] && MACH=armv7l
case "$MACH" in
  armv6l|armv7l)
    # SQLCipher (the encrypted databases, agentos/dbcrypt.py) has no 32-bit ARM wheel, and its
    # source needs OpenSSL headers and minutes of compiling: a 32-bit Pi keeps plain databases
    # and says so. Its Python can report aarch64, so the marker alone doesn't skip it.
    UV_PI_ARGS="--extra-index-url https://www.piwheels.org/simple --index-strategy unsafe-best-match --no-install-package sqlcipher3" ;;
esac

# `uv sync`, backgrounded with a heartbeat. On a Pi a source build is minutes of
# silence at full CPU, and silence reads as a hang — so a dot every few seconds
# says "working, not stuck". Backgrounded so `wait` yields uv's OWN exit status
# (a `| tee` pipe would report tee's, which is the reason live output was dropped
# before); the log is still written, for the failure classifier below. POSIX sh:
# no pipefail, no process substitution, `$UV_PI_ARGS` intentionally word-split.
# Up to three tries when the network is what failed (a Pi 3 on weak Wi-Fi timed out reaching
# PyPI half-way through, and was fine a minute later). uv keeps what it already downloaded,
# so a retry fetches only the rest. Anything else is said at once, as before.
run_uv_sync() {
  _try=1
  while :; do
    UV_HTTP_TIMEOUT="${UV_HTTP_TIMEOUT:-120}" uv sync $UV_PI_ARGS >"$UVSYNC_LOG" 2>&1 &
    _uvpid=$!
    while kill -0 "$_uvpid" 2>/dev/null; do
      printf '.'
      sleep 5
    done
    wait "$_uvpid" && return 0
    _rc=$?
    [ "$_try" -lt 3 ] && grep -qiE "timed out|error sending request|Failed to fetch|client error \(Connect\)|dns error|connection (reset|refused)" "$UVSYNC_LOG" \
      || return "$_rc"
    echo ""
    warn "the network dropped while fetching packages; trying again ($((_try + 1)) of 3)"
    sleep $((_try * 15))
    _try=$((_try + 1))
  done
}

# Pin the interpreter. `requires-python = ">=3.10"` has no ceiling, so on a fresh
# machine uv provisions the NEWEST CPython it can — and the newest is where wheels
# have not caught up yet: cryptography 49, pydantic-core and friends ship prebuilt
# wheels for 3.11–3.13 but not the bleeding-edge release, so uv falls back to
# compiling them (cryptography needs Rust) and the install dies on a 64-bit Pi for
# a reason that has nothing to do with ARM. `.python-version` fixes the interpreter
# at a version with full wheel coverage; this clears a `.venv` a previous run built
# on a different Python so the pin actually takes — uv rebuilds it from the lock.
PYPIN=""
[ -f .python-version ] && PYPIN="$(cat .python-version 2>/dev/null)"
if [ -n "$PYPIN" ] && [ -x .venv/bin/python ]; then
  _have="$(.venv/bin/python -c 'import sys;print("%d.%d"%sys.version_info[:2])' 2>/dev/null)"
  case "$_have" in
    "$PYPIN"|"$PYPIN".*) : ;;                              # already the pinned line
    "") rm -rf .venv ;;                                    # unusable, rebuild
    *) say "rebuilding the environment on Python $PYPIN (was $_have — too new for prebuilt wheels)"; rm -rf .venv ;;
  esac
fi

say "installing dependencies (this fetches Python too, if needed)"
if [ -n "$UV_PI_ARGS" ]; then
  echo "   (32-bit Raspberry Pi — using piwheels prebuilt ARM wheels so packages download instead of compiling; anything not on piwheels still compiles, which is slow)"
elif [ -n "$PYPIN" ]; then
  echo "   (using Python $PYPIN, which has prebuilt wheels for every dependency, so nothing is compiled)"
fi
printf '   working'
if run_uv_sync; then
  echo ""                                               # close the dotted line
  rm -f "$UVSYNC_LOG"
  ok "dependencies ready"
else
  echo ""
  cat "$UVSYNC_LOG"                                      # show what actually failed
  # A cryptography source build, spotted by any of its telltales — the OpenSSL 3.0
  # `#error`, a Rust/cargo failure, "could not compile cryptography". All three are
  # SYMPTOMS: they only appear once uv has fallen back to building from source, and on
  # 32-bit ARM the reason it fell back is almost always glibc. cryptography's armv7
  # wheel needs glibc 2.31 from 46.0.4 on, so on Buster (2.28) uv found no wheel and
  # compiled. pyproject.toml now locks 46.0.3 on armv7, the newest release whose
  # wheel is tagged manylinux_2_28, so Buster downloads it. (Verified in an armv7
  # Buster container: `uv sync --no-build` installs it from the wheel.)
  if grep -qiE "MUST be linked with OpenSSL 3|OpenSSL 3\.0\.0 or later|cargo|rust(c| compiler|>=| toolchain)|requires rust|maturin|setuptools[_-]rust|could not compile .?cryptography" "$UVSYNC_LOG" 2>/dev/null; then
    rm -f "$UVSYNC_LOG"
    _g="$(ldd --version 2>/dev/null | head -1 | grep -oE '[0-9]+\.[0-9]+' | tail -1)"
    _gmaj="${_g%%.*}"; _gmin="$(printf '%s' "${_g#*.}" | tr -cd '0-9')"
    [ -z "$_gmin" ] && _gmin=0
    # This copy's 32-bit wheel needs glibc 2.31 (cryptography 50); 0.99.0's, on Buster, 2.28.
    _floor=31; [ -n "$OLDPI_LEGACY" ] && _floor=28
    case "$MACH" in
      armv7l)
        if [ "$_gmaj" = 2 ] && [ "$_gmin" -lt "$_floor" ] 2>/dev/null; then
          die "cryptography could not install because this OS is too old for its prebuilt 32-bit ARM wheel.
   That wheel needs glibc 2.${_floor}; this system has glibc ${_g:-older}. Raspberry Pi OS Bullseye is 2.31.

   Put 64-bit Raspberry Pi OS Bookworm on this Pi (Raspberry Pi Imager) and re-run me."
        else
          die "cryptography tried to compile on this 32-bit Pi, and it should not have to. Its prebuilt
   wheel runs on glibc 2.${_floor} and newer, and this system has glibc ${_g:-unknown}. That usually means
   an old uv, or a copy of Bento older than this installer. Update both and re-run the install line:
       uv self update
       git -C \"$DIR\" checkout -- uv.lock agentos/ui/index.html && git -C \"$DIR\" pull --ff-only
   If it still compiles, run 'uv sync -v' and look for the cryptography line: it says which wheel it skipped."
        fi ;;
      armv6l)
        # armv6 (Pi Zero / 1) is not armv7 — the manylinux wheel does not apply, so
        # cryptography must be built, which needs OpenSSL 3.0 (Bookworm) and rustup.
        die "this is an armv6 Pi (Zero / 1), which has NO prebuilt cryptography wheel at all — the 32-bit
   wheel is armv7-only. Either use a newer Pi (Zero 2 W / 3 / 4 / 5) with 64-bit Bookworm, where
   everything is prebuilt, or compile it on Bookworm (needs OpenSSL 3.0, so not Buster/Bullseye):
       curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y
       . \"\$HOME/.cargo/env\" && sudo apt install -y $APT_BUILD_DEPS
   Ensure at least 1 GB of swap first; the build is slow and can still fail on armv6." ;;
      *)
        # 64-bit (aarch64 / x86-64) DOES have a wheel — for 3.11–3.13. Reaching a Rust
        # compile here means uv picked a Python too new for the wheel (3.14+). The pin
        # above prevents it; if we still got here, the pin was missing or overridden.
        die "cryptography tried to compile with Rust on a 64-bit machine, where a prebuilt wheel exists —
   which means uv used a Python too new for it (3.14+). This copy pins Python to ${PYPIN:-3.13}
   in .python-version to avoid exactly that.

   Delete the environment and re-run me so the pin takes effect:
       rm -rf .venv
   If it recurs, uv is ignoring the pin — force the interpreter explicitly:
       uv python install ${PYPIN:-3.13} && uv sync --python ${PYPIN:-3.13}" ;;
    esac
  # "you likely need to install ffi.h" and its siblings mean exactly one thing —
  # a source compile with no C toolchain — so name the fix and, with permission,
  # apply it and try once more rather than making the machine be told twice.
  elif grep -qiE "ffi\.h|Python\.h|openssl/|libffi|command .(gcc|cc). failed|need to install.*development|Microsoft Visual C" "$UVSYNC_LOG" 2>/dev/null; then
    warn "a dependency had no prebuilt wheel for this machine and was COMPILED from source, but the C build tools are missing."
    if ensure_build_deps; then
      printf '   working'
      if run_uv_sync; then
        echo ""
        rm -f "$UVSYNC_LOG"
        ok "dependencies ready (after installing the build tools)"
      else
        echo ""
        rm -f "$UVSYNC_LOG"
        die "a dependency still failed to build after installing the tools — the output above says why.
   If it is cryptography, it needs a modern Rust (rustup), not just the C tools; 64-bit Pi OS avoids it."
      fi
    else
      rm -f "$UVSYNC_LOG"
      die "a dependency must be compiled and the build tools are missing. Install them, then re-run this installer:
     sudo apt install -y $APT_BUILD_DEPS
   On a Raspberry Pi, 64-bit Pi OS avoids this entirely — every dependency ships a prebuilt wheel
   there, so nothing is compiled. cryptography on 32-bit additionally needs a modern Rust via rustup
   (Debian's 'cargo' is too old), which is one more reason to prefer 64-bit Pi OS."
    fi
  else
    rm -f "$UVSYNC_LOG"
    die "dependency install failed — the output above says why"
  fi
fi

# ---------------------------------------------------------------------------
# 2b. what THIS machine can do — asked of AgentOS, not decided here.
#
# `osdetect` already knows the distro, its package manager and whether a login
# session is even possible, and `components.py` and the Settings panel both read
# it. A second copy of that knowledge in shell is precisely the mistake the old
# hardcoded apt block made: it drifted, and the half that drifted was the one
# nobody was running. So this asks, and then only offers what came back.
#
# It is done HERE, immediately after the dependencies exist, because everything
# below is a choice — and offering somebody a Wayland login session on a Mac, or
# silently not mentioning it on Linux, are the same failure in two directions.
# ---------------------------------------------------------------------------
OS_ID=""; OS_PRETTY=""; OS_MANAGER=""
eval "$(uv run python - <<'PY' 2>/dev/null || true
import shlex
from agentos import osdetect
d = osdetect.detect()
for k, v in (("OS_ID", d.get("os") or ""),
             ("OS_PRETTY", d.get("pretty") or ""),
             ("OS_MANAGER", d.get("manager") or "")):
    print("%s=%s" % (k, shlex.quote(str(v))))
PY
)"

say "this machine: ${OS_PRETTY:-$(uname -s)}"
if [ -z "$OS_MANAGER" ]; then
  echo "   no package manager Bento knows, so extras will be listed and not installed"
fi

# ---------------------------------------------------------------------------
# 3. hand off to the AgentOS installer
#
# This step used to live here as a hardcoded apt block: `command -v apt-get`,
# then a fixed list of Debian package names. It had two faults that only show up
# on somebody else's machine. Behind that apt test, every Fedora, Arch and
# openSUSE user was silently offered NOTHING and told the install had succeeded.
# And the package list, being a second copy, drifted from the real one — it was
# still missing python3-gi-cairo long after that was known to be the difference
# between a desktop and a black screen at login.
#
# So it is not duplicated here any more. `agentos installer` detects the distro,
# resolves the package names for it, shows each licence, and installs only what
# is agreed to — and it is the same catalogue the desktop's Settings panel uses,
# so there is one list to keep true instead of three.
# ---------------------------------------------------------------------------
# What a new person met here was the whole catalogue: thirty-two extras with their licences and
# their shell scripts, about 400 lines, and with the script piped in (the documented way) nobody
# was even asked. One of them matters on the first day, so that one is asked about, by name.
# The rest wait in `bento installer` and in Settings, and are offered when something needs them.
if [ -n "$ASSUME_YES" ]; then
  uv run bento installer --yes || true
elif [ "$(uname -s)" = "Linux" ] && ! uv run python -c 'from agentos import tools; raise SystemExit(0 if tools.sandbox_mechanism() else 1)' 2>/dev/null; then
  echo
  say "one thing worth adding: a sandbox for the commands your agents run"
  echo "   It keeps them inside your Bento folder. Without it, they ask you every time."
  if ask_yes "add it? (bubblewrap, a small package. It may ask for your password)"; then
    uv run bento installer --only sandbox </dev/tty || gap "no sandbox yet, so each command asks you first. Later: bento installer --only sandbox"
  else
    gap "no sandbox, so each command your agents run asks you first. Later: bento installer --only sandbox"
  fi
fi

if command -v claude >/dev/null 2>&1; then
  # Several installs of the CLI on one machine is normal (Homebrew, the official
  # installer, \`claude migrate-installer\`) and AgentOS picks the newest itself.
  # An old one FIRST on PATH is still worth naming: it is what the user's own
  # shell will run.
  cver=$(claude --version 2>/dev/null | head -1)
  case "$cver" in
    1.*) gap "the \`claude\` on your PATH is $cver — Bento will use a newer one if you have it; upgrade with: npm i -g @anthropic-ai/claude-code" ;;
  esac
fi

# ---------------------------------------------------------------------------
# 3b. put `bento` on PATH.
#
# Everything this script prints at the end — `bento tui`, `bento setup`,
# `bento doctor` — assumed a command that was never installed. The binaries live
# in the repo's own .venv, which nothing is going to find, so the last line of a
# successful install was advice you could not follow.
#
# A two-line shim rather than a symlink into .venv/bin: the venv's console script
# hardcodes its interpreter path, so a symlink works but breaks silently the day
# the repo moves. `uv run --project` re-resolves, and it also keeps working after
# `uv sync` swaps the Python underneath.
# ---------------------------------------------------------------------------
BIN="$HOME/.local/bin"
mkdir -p "$BIN"

# The shim resolves `uv` by ABSOLUTE PATH, decided here, where we have just proven
# one works. `exec uv run …` was the old line and it inherits this script's widened
# PATH only by luck: it is correct for an interactive shell that can already find
# `bento` in the same directory, and wrong everywhere PATH is not the user's —
# a systemd unit, a cron line, a .desktop Exec=, a `sudo -u`. Each of those got
# "uv: not found" from a command that is plainly installed.
#
# The `command -v` fallback is what keeps it working after `uv self update` moves
# the binary, or after a distro package replaces it.
UV_BIN="$(command -v uv 2>/dev/null || echo uv)"
for cmd in bento agentos; do
  cat > "$BIN/$cmd" <<SHIM
#!/bin/sh
# Installed by AgentOS's install.sh. Safe to delete; re-run the installer to restore.
UV="$UV_BIN"
[ -x "\$UV" ] || UV="\$(command -v uv 2>/dev/null)"
if [ -z "\$UV" ]; then
  echo "$cmd: uv is missing — it is what runs Bento." >&2
  echo "  reinstall it:  curl -fsSL https://astral.sh/uv/install.sh | sh" >&2
  exit 127
fi
exec "\$UV" run --project "$DIR" $cmd "\$@"
SHIM
  chmod +x "$BIN/$cmd"
done

# Prove the shim runs before telling anyone it exists. Everything below — the PATH
# advice, the closing "terminal: bento tui" — is a claim about a command, and this
# is the cheapest possible check that the claim is true.
if "$BIN/bento" --help >/dev/null 2>&1; then
  say "installed the 'bento' command (and 'agentos') in $BIN"
else
  warn "wrote $BIN/bento but it does not run — its output:"
  "$BIN/bento" --help 2>&1 | head -n 5 | sed 's/^/     /'
  gap "the 'bento' command is broken; run Bento with: cd $DIR && uv run bento"
fi

# On PATH for the shell that will run them next? Asked of $ORIG_PATH — the PATH we
# were STARTED with — never of $PATH, which this script widened itself in step 2 and
# which therefore always contains $BIN and always answers yes. See the note at the
# top of the file: that one substitution is what silently disabled everything below.
case ":$ORIG_PATH:" in
  *":$BIN:"*) ON_PATH=1 ;;
  *) ON_PATH="" ;;
esac
if [ -z "$ON_PATH" ]; then
  # Appended, and said out loud. A PATH line added silently to somebody's shell is
  # the kind of thing they should be able to find later — hence the marker comment.
  #
  # Which files: every rc that already exists, PLUS the one the user's login shell
  # reads even if it does not exist yet. `[ -f "$rc" ] || continue` alone was not
  # enough — a fresh Debian/Alpine/Arch account, a Docker image, or anyone whose
  # shell is zsh with no ~/.zshrc got NOTHING written and no error, which is the
  # same "installed but not found" this block exists to prevent.
  case "${SHELL:-}" in
    # Two files for zsh, because its split is the one that bites: .zshrc covers the
    # interactive terminal, .zprofile covers login (which is what SSH gives you).
    */zsh)  want="$HOME/.zshrc $HOME/.zprofile" ;;
    */bash) want="$HOME/.bashrc" ;;
    */fish) want="" ;;          # different syntax entirely; handled in the gap below
    *)      want="$HOME/.profile" ;;
  esac
  for w in $want; do
    [ -f "$w" ] || : > "$w"
  done

  # `.zprofile` is in this list because `.zshrc` is not enough on its own: zsh reads
  # it for INTERACTIVE shells only. A zsh user typing in a terminal is fine, but
  # `ssh host 'bento service status'` — a login, non-interactive shell — reads
  # .zshenv/.zprofile/.zlogin and never .zshrc, so the command was still not found
  # over SSH, which is exactly where a headless machine is driven from. bash has the
  # mirror-image split and `.profile` already covers its login side.
  added=""
  for rc in "$HOME/.bashrc" "$HOME/.zshrc" "$HOME/.zprofile" "$HOME/.profile"; do
    [ -f "$rc" ] || continue
    if grep -Eq 'added by (Bento|AgentOS) installer' "$rc" 2>/dev/null; then
      added="$added $rc(already)"
      continue
    fi
    printf '\n# added by Bento installer\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "$rc"
    added="$added $rc"
  done
  if [ -n "$added" ]; then
    say "added $BIN to your PATH in:$added"
    # Name the file THIS user's shell actually reads. The message was hardcoded to
    # `. ~/.bashrc`, which is wrong for the zsh users who are the default on macOS
    # and common on Linux — they ran it, nothing changed, and the next step was to
    # work out for themselves that they wanted ~/.zshrc. A script cannot source
    # anything into the shell that invoked it (that is what makes this a gap and
    # not a step), so the least it can do is print the exact line to paste.
    case "${SHELL:-}" in
      */zsh)  rc_now="$HOME/.zshrc" ;;
      */bash) rc_now="$HOME/.bashrc" ;;
      *)      rc_now="$HOME/.profile" ;;
    esac
    # Also carried to the closing block: it is the single next thing the user has to
    # do, and a line buried in a list headed "working, with these gaps" is not where
    # a required step belongs.
    SOURCE_ME="$rc_now"
    gap "\`bento\` is not on the PATH of THIS shell yet — see the line above the gaps"
  else
    gap "add this to your shell profile:  export PATH=\"\$HOME/.local/bin:\$PATH\""
  fi
  case "${SHELL:-}" in
    */fish) gap "fish uses different syntax:  fish_add_path \$HOME/.local/bin" ;;
  esac
  # This script's own remaining steps must not depend on the rc file it just wrote.
  PATH="$BIN:$PATH"; export PATH
fi

# ---------------------------------------------------------------------------
# 3c. the address it answers on, if that was asked for.
#
# Before the launcher, so the service that starts below comes up already bound the
# way it was asked for rather than binding to loopback and needing a restart to
# move — and so the systemd unit / LaunchAgent bakes in the right port, which it
# reads from the config at install time.
# ---------------------------------------------------------------------------
# The BIND is decided before the PORT on purpose. `bento remote --port` verifies the
# port by really binding it, against whichever interface the config currently names —
# and macOS refuses 127.0.0.1:80 to a non-root process while allowing 0.0.0.0:80, so
# checking the port while the config still said loopback reported a refusal for a
# setup that was two lines from working.
if [ -n "$PASSPHRASE" ]; then
  # 0.0.0.0 unless a specific interface was named. --bind ALONE is deliberately not
  # enough: binding off loopback without a passphrase is refused by `serve` anyway
  # (the agent has a real shell, so an open port is an open shell), and quietly
  # accepting the flag here would teach that it works.
  bind_to="${BIND:-0.0.0.0}"
  say "turning on remote access (binding $bind_to)"
  if uv run bento remote --on --passphrase "$PASSPHRASE" --bind "$bind_to" >/dev/null 2>&1; then
    ok "reachable from your network — sign in with that passphrase"
    gap "this machine now answers on $bind_to. If it faces the internet, put it behind a tunnel or a firewall."
    REMOTE_ON=1
  else
    # Never a silent half-state: refusing is usually the passphrase being too short,
    # and leaving it on loopback is the safe outcome to report.
    warn "could not enable remote access — still loopback only"
    gap "set it yourself:  bento remote --on --passphrase '<something long>' --bind $bind_to"
  fi
elif [ -n "$INTERACTIVE" ] && ! uv run bento remote 2>/dev/null | head -1 | grep -q 'ON'; then
  # `--bind` on its own still does not open anything — but somebody who typed it
  # was asking for exactly this, and answering them with a warning and nothing else
  # is a refusal where a question belongs. The interface they named is carried into
  # the offer; the passphrase is still the thing that decides.
  if [ -n "$BIND" ]; then
    warn "--bind=$BIND on its own is not enough: binding off loopback needs a passphrase."
    warn "Bento hands whoever loads it a real shell, so an open port is an open shell."
  fi
  # ASK, on a machine with somebody at the keyboard.
  #
  # Loopback-only is the right default and it stays the default — but on the box
  # this install is written for (a Pi, reached over SSH, no screen) it is also the
  # setting that makes everything that was just installed unreachable. The desktop
  # is a browser page; a machine with no browser and a closed port is an install
  # nobody can look at, and the only thing that said so was one line at the end of
  # a long log.
  #
  # Deliberately NOT covered by --yes: opening a port here opens a shell, and
  # "yes to every optional install" is not consent to that. It needs a passphrase
  # a person chose, so an unattended install cannot reach this at all.
  bind_to="${BIND:-0.0.0.0}"
  echo
  say "this machine answers on 127.0.0.1 only — nothing else on your network can reach it"
  echo "   Bento is a desktop in a browser, so on a machine with no screen that"
  echo "   means nothing can open it. Turning it on binds $bind_to and requires a"
  echo "   passphrase to sign in."
  echo "   (You can do it later instead: bento remote --on)"
  if ask_deliberate "make this machine reachable from your phone or laptop?"; then
    # WHO signs in, asked as a choice rather than assumed.
    #
    # A passphrase is not a user. On a machine with no accounts you sign in with
    # one shared secret and you are the machine itself — which is the right shape
    # for one person and one Pi, and is genuinely confusing if you expected a
    # username. The alternative is real and this is the moment to offer it, but
    # NOT as a second secret: `remote.lock_kind` is explicit that accounts win and
    # a passphrase in front of them is dead config, so this is one question with
    # two answers, not two questions.
    echo
    echo "   Two ways to sign in:"
    echo "     1  a passphrase — one secret, for whoever uses this machine."
    echo "        Simplest, and right for one person and one machine."
    echo "     2  an account — your own username and password."
    echo "        This machine then asks who you are at the keyboard too; everything"
    echo "        already here becomes that first account's, and it is an admin."
    ask_line "1 or 2" "1"
    # Kept in its own variable, because `ask_line` writes ANSWER and the retry
    # loop asks for a username with it — so re-testing ANSWER for the MODE meant
    # that a mistyped password on the account path silently dropped you into the
    # passphrase path, which then reported "sign in with that passphrase" for a
    # machine where you had just been asked to choose a username.
    signin="$ANSWER"
    tries=0
    while [ "$tries" -lt 3 ]; do
      tries=$((tries + 1))
      if [ "$signin" = "2" ]; then
        ask_line "a username" "$(id -un 2>/dev/null || echo me)"
        who="$ANSWER"
        ask_secret "a password for $who (8 characters or more):"
        pass1="$SECRET"
        ask_secret "again:"
        pass2="$SECRET"
        SECRET=""
        [ -n "$pass1" ] || { warn "nothing typed — staying on loopback"; break; }
        if [ "$pass1" != "$pass2" ]; then warn "those did not match"; continue; fi
        # Two calls, because they are two facts: WHO may sign in, and THAT this
        # machine answers off loopback. The account is the lock, so `remote --on`
        # needs no passphrase once it exists — and if the account is refused
        # (a name already taken, a password too short) the port is never opened,
        # which is the safe way round.
        if user_out="$(uv run bento user add "$who" --password "$pass1" --role admin 2>&1)"; then
          if remote_out="$(uv run bento remote --on --bind "$bind_to" 2>&1)"; then
            ok "reachable from your network — sign in as $who"
            gap "this machine now answers on $bind_to. If it faces the internet, put it behind a tunnel or a firewall."
            REMOTE_ON=1
            REMOTE_WHO="$who"
            break
          fi
          printf '%s\n' "$remote_out" | sed -n '1,3p' | sed 's/^/   /'
        else
          printf '%s\n' "$user_out" | sed -n '$p' | sed 's/^/   /'
        fi
      else
        ask_secret "a passphrase to sign in with (8 characters or more):"
        pass1="$SECRET"
        ask_secret "again:"
        pass2="$SECRET"
        SECRET=""
        [ -n "$pass1" ] || { warn "nothing typed — staying on loopback"; break; }
        if [ "$pass1" != "$pass2" ]; then warn "those did not match"; continue; fi
        # One call, and it is the same one the flag path makes. Its refusal is shown
        # verbatim rather than paraphrased here, where the rule would drift from
        # `remote.passphrase_problem` the first time that rule changes.
        if remote_out="$(uv run bento remote --on --passphrase "$pass1" --bind "$bind_to" 2>&1)"; then
          ok "reachable from your network — sign in with that passphrase"
          gap "this machine now answers on $bind_to. If it faces the internet, put it behind a tunnel or a firewall."
          REMOTE_ON=1
          break
        fi
        printf '%s\n' "$remote_out" | sed -n '1,3p' | sed 's/^/   /'
      fi
      if [ "$tries" -ge 3 ]; then
        warn "leaving remote access off"
        gap "turn it on when you have chosen one:  bento remote --on"
      fi
    done
    pass1=""; pass2=""
  else
    gap "reachable from elsewhere later:  bento remote --on"
  fi
elif [ -n "$BIND" ]; then
  # Nobody to ask (a systemd unit, a container build, CI). Never silently applied:
  # `serve` refuses it anyway, and accepting it here would teach that it worked.
  warn "--bind=$BIND ignored: binding off loopback needs a passphrase."
  warn "Bento hands whoever loads it a real shell, so an open port is an open shell."
  gap "reachable from your network:  --passphrase='<something long>' --bind=$BIND"
fi

if [ -n "$PORT_WANTED" ]; then
  say "setting the port to $PORT_WANTED"
  # `bento remote --port` prints the refusal itself, having ASKED the kernel rather
  # than assuming from the number. The rule of thumb everyone reaches for — "below
  # 1024 needs root" — is true on Linux and false on macOS, and even on Linux it is
  # only true until somebody lowers net.ipv4.ip_unprivileged_port_start, which
  # containers routinely do. So the output is shown rather than a guess printed here.
  if port_out="$(uv run bento remote --port "$PORT_WANTED" 2>&1)"; then
    ok "port $PORT_WANTED"
    case "$port_out" in
      *"will not let Bento listen"*)
        printf '%s\n' "$port_out" | sed -n '/will not let Bento listen/,$p' \
          | grep -v '^remote access:\|^  binds:\|^  reach:' | sed 's/^/  /'
        gap "port $PORT_WANTED needs the one-time step printed above before it will bind"
        ;;
    esac
  else
    warn "could not set the port — staying on the default"
    gap "set it yourself:  bento remote --port $PORT_WANTED"
  fi
fi

# The footprint profile. Set before the first run, so a small machine never even
# fetches the 12 MB MCP catalogue it is not going to keep. Left alone otherwise:
# the server resolves "auto" from this machine's RAM on its first boot and writes
# down what it chose, which `bento profile` then reports.
if [ -n "$PROFILE" ]; then
  say "setting the footprint profile to $PROFILE"
  if prof_out="$(uv run bento profile "$PROFILE" 2>&1)"; then
    printf '%s\n' "$prof_out" | sed -n '1p' | sed 's/^/  /'
  else
    warn "could not set the profile — the machine will decide on first run"
    gap "set it yourself:  bento profile $PROFILE"
  fi
fi

# Tailscale, when the line carries an auth key: the way a Zero on another network
# reaches its hub. Its own installer and `tailscale up` need root; the ladder is the
# usual one (passwordless sudo, a sudo prompt when somebody is at it, else the command
# handed back). The key is passed once and kept by nothing here.
if [ -n "$TS_KEY" ]; then
  say "joining your tailnet (Tailscale)"
  ts_root() {
    if [ "$(id -u)" = 0 ]; then "$@"
    elif command -v sudo >/dev/null 2>&1 && sudo -n true 2>/dev/null; then sudo "$@"
    elif command -v sudo >/dev/null 2>&1 && [ -c /dev/tty ] && (: </dev/tty) 2>/dev/null; then sudo "$@" </dev/tty
    else return 1; fi
  }
  if ! command -v tailscale >/dev/null 2>&1; then
    if curl -fsSL https://tailscale.com/install.sh | sh; then
      ok "Tailscale installed (BSD-3-Clause)"
    else
      warn "could not install Tailscale"
      gap "install it yourself: curl -fsSL https://tailscale.com/install.sh | sh"
    fi
  fi
  if command -v tailscale >/dev/null 2>&1; then
    TS_NAME="bento-$(hostname 2>/dev/null | tr -cd 'A-Za-z0-9-' | cut -c1-40)"
    # tailscale reads the key from a file when it starts with file:, so it is not on a command line
    TS_FILE=$(mktemp)
    printf '%s' "$TS_KEY" > "$TS_FILE"
    if ts_root tailscale up --authkey="file:$TS_FILE" --hostname="$TS_NAME" >/dev/null 2>&1; then
      rm -f "$TS_FILE"
      ok "on your tailnet as $TS_NAME ($(tailscale ip -4 2>/dev/null | head -n1))"
    else
      rm -f "$TS_FILE"
      warn "Tailscale did not accept that key (or needs root)"
      gap "join yourself: sudo tailscale up --hostname=$TS_NAME"
    fi
  fi
fi

# A Zero announces itself to its hub as well as on its own network: Tailscale carries no
# broadcasts, so on a tailnet the hub hears it only by being sent to.
if [ -n "$HUBS" ]; then
  if uv run bento pool hub "$HUBS" >/dev/null 2>&1; then
    ok "this machine announces itself to $HUBS"
  else
    warn "could not record the hub's addresses"
    gap "record them yourself:  bento pool hub $HUBS"
  fi
fi

# Set up by the Bento that leads your community, rather than here: the key makes it
# zero-touch, --wait shows a code to type there. Either way nothing is granted until
# that machine's admin (or their automatic key) enables this one.
if [ -n "$ENROLL" ]; then
  say "carrying your community's enrolment key"
  if printf '%s\n' "$ENROLL" | uv run bento pool enroll - >/dev/null 2>&1; then
    ok "this machine is set up by your community's leader as soon as it hears it"
  else
    warn "that is not an enrolment key (it starts with bento-enroll-1.)"
    gap "carry it yourself:  bento pool enroll <key>"
  fi
elif [ -n "$WAIT_SETUP" ]; then
  uv run bento pool wait on >/dev/null 2>&1 && \
    ok "waiting to be set up by another Bento on this network — \`bento pool wait\` shows the code"
fi

# A browser for Bento (ownbrowser.py). The Web window, recordings and pictures of pages need
# Chromium, and a server or a fresh machine often has none, so the install gets Bento its
# own: about 170 MB from Google into this user's own folder, no password. It ships with
# Bento (the owner's call, 2026-12); --no-browser leaves it out, and a Zero has no Web
# window. Where there is no such build (a Raspberry Pi) the command says which package to
# install, and that line is passed on.
if [ -z "$NO_BROWSER" ] && [ -z "$ZERO" ]; then
  if ! uv run bento browser status 2>/dev/null | grep -q "Bento uses its own browser"; then
    say "getting Bento a browser of its own"
    if uv run bento browser install --yes; then
      ok "Bento has its own browser"
    else
      gap "no browser of Bento's own yet — later: bento browser install"
    fi
  fi
fi

# ---------------------------------------------------------------------------
# 4. install the launcher
# ---------------------------------------------------------------------------
if [ "$SERVICE" = 1 ]; then
  say "adding Bento to your apps, and starting it when you log in"
  if LAUNCH="$(uv run bento install 2>&1)" && ! printf '%s' "$LAUNCH" | grep -q '✗'; then
    ok "done"
  else
    printf '%s\n' "$LAUNCH"
    warn "that step reported a problem. Bento still runs with 'bento'"
  fi
else
  say "skipping the launcher and login service (--no-service)"
fi

# Bento on this machine's own screen at start. Asked for with --screen (the hub's Install
# form ticks it), so --yes answers the question `bento screen on` would ask.
if [ -n "$SCREEN" ]; then
  say "opening Bento on this machine's screen when it starts"
  if uv run bento screen on --yes; then
    ok "a screen plugged in here shows the Office and listens"
  else
    warn "the screen step did not finish"
    gap "finish it:  bento screen on"
  fi
fi

# ---------------------------------------------------------------------------
# 5. prove it. WHY THIS EXISTS:
#
# Every failure this project has shipped looked like a successful install. A
# wheel that unpacked and a server that could not start; a bridge whose flags the
# installed CLI did not have; a first-run screen that answered 404 because the
# process predated the route. In every case the installer said "done".
#
# So the last thing it does is start the server on a spare port, ask it the one
# question that requires the whole stack to be alive — the setup arc, which needs
# config, database and routes — and then stop it. A spare port because a machine
# that is already running AgentOS must not have its session disturbed by its own
# installer.
# ---------------------------------------------------------------------------
if [ "$VERIFY" = 1 ]; then
  say "starting it once to check it actually works"
  uv run bento serve --port "$PROBE_PORT" --no-browser >/tmp/agentos-verify.$$ 2>&1 &
  probe_pid=$!
  verified=""
  i=0
  # A Pi 3 starting this check while the login service starts Bento too (and Chromium shows
  # the steps) took longer than a minute, so a small machine gets three.
  wait_s=60
  mem_kb=$(awk '/^MemTotal:/ {print $2}' /proc/meminfo 2>/dev/null || echo 0)
  [ "${mem_kb:-0}" -gt 0 ] && [ "${mem_kb:-0}" -lt 2000000 ] && wait_s=180
  while [ "$i" -lt "$wait_s" ]; do
    i=$((i + 1))
    sleep 1
    kill -0 "$probe_pid" 2>/dev/null || break     # it died; stop waiting for it
    if curl -fsS -m 3 -o /dev/null "http://127.0.0.1:${PROBE_PORT}/api/onboarding" 2>/dev/null; then
      verified=1
      break
    fi
  done
  kill "$probe_pid" 2>/dev/null || true
  wait "$probe_pid" 2>/dev/null || true

  if [ -n "$verified" ]; then
    ok "it starts, serves the desktop, and answers"
    rm -f "/tmp/agentos-verify.$$"
  else
    warn "Bento installed, but the server did not answer within ${wait_s}s."
    echo "   The last lines of its output:"
    tail -n 15 "/tmp/agentos-verify.$$" 2>/dev/null | sed 's/^/     /'
    echo "   Full log: /tmp/agentos-verify.$$"
    echo "   Try it yourself:  cd $DIR && uv run bento serve"
    die "stopping here rather than reporting a success nobody checked"
  fi
fi

# ---------------------------------------------------------------------------
# 6. leave it RUNNING.
#
# Step 5 proves the stack can start; it does not leave anything up. On a server
# nobody is going to log into, "installed" has to mean "listening" — a login
# service that only starts at login is not started on a box where nobody logs in.
# `bento install` already enables systemd linger for that; this is the part that
# checks the promise was kept, and starts it by hand when it was not.
# ---------------------------------------------------------------------------
PORT=$(uv run python -c 'from agentos import config as c; print(c.load_config().get("port") or 8321)' 2>/dev/null || echo 8321)
# The address to PROBE, which is not always the address it BINDS. A server bound to
# one specific interface (--bind=192.168.1.5) does not answer on 127.0.0.1 at all,
# and probing loopback would report a perfectly healthy machine as "did not come up"
# — then start a second copy beside the one that was already working. 0.0.0.0 and
# loopback both answer on 127.0.0.1, so only a named interface changes the probe.
PROBE_HOST=127.0.0.1
case "$BIND" in
  ''|0.0.0.0|::|127.0.0.1|localhost) ;;
  *) PROBE_HOST="$BIND" ;;
esac
# Any HTTP answer counts, including 401: a machine with accounts is locked, and
# locked is a running server, not a broken one.
listening() { [ "$(curl -s -m 3 -o /dev/null -w '%{http_code}' "http://${PROBE_HOST}:${PORT}/api/platform" 2>/dev/null)" != "000" ]; }

# Whether anything is actually listening when this script ends. The last lines used
# to print "✓ AgentOS is running." whenever the service step had been ATTEMPTED —
# so a box with no systemd (a container, a non-systemd distro, SSH with no user bus)
# reported the service failing to come up in the middle and then claimed it was
# running four lines later. Both sentences were on the screen at once. This variable
# is the one that gets the last word.
RUNNING=""

if [ "$SERVICE" = 0 ]; then
  say "not started (--no-service) — run it with: cd $DIR && uv run bento serve"
elif listening; then
  ok "already serving on ${PROBE_HOST}:${PORT}"
  RUNNING=1
else
  say "starting the service"
  case "$(uname -s)" in
    Darwin) launchctl kickstart -k "gui/$(id -u)/com.agentos.server" >/dev/null 2>&1 || true ;;
    Linux)  systemctl --user start agentos >/dev/null 2>&1 || true ;;
  esac
  i=0
  while [ "$i" -lt 20 ] && ! listening; do i=$((i + 1)); sleep 1; done
  if listening; then
    ok "serving on ${PROBE_HOST}:${PORT}"
    RUNNING=1
  else
    # Not a failure of the install — step 5 already proved it runs. This is the
    # service manager, which is a different problem with a different fix, and
    # `bento service start` now performs it on whichever supervisor exists (or
    # none, in which case it starts the server directly and says so).
    gap "the background service did not come up; start it with: bento service start"
    warn "installed and working, but not running as a service yet"
  fi
fi

# ---------------------------------------------------------------------------
# 7. the environment check, AFTER it has run once.
#
# Deliberately last. Run before the first start, doctor reports a fresh install's
# empty state as damage — "db check failed: unable to open database file" is the
# database not existing YET, on a machine where nothing has opened it. A red ✗ on
# every clean install teaches people to ignore the one tool that tells them when
# something is genuinely wrong.
# ---------------------------------------------------------------------------
# Its whole report was printed here: some thirty lines, most of them things a new machine simply
# hasn't got yet, right where somebody looks for "it worked". What is broken is still said.
DOCTOR="$(uv run bento doctor 2>/dev/null | sed 's/\x1b\[[0-9;]*m//g' | grep -A1 '^ *✗' | grep -v '^--' || true)"
if [ -n "$DOCTOR" ]; then
  warn "the health check found something to fix:"
  printf '%s\n' "$DOCTOR"
  echo "   everything it looked at:  bento doctor"
fi

# ---------------------------------------------------------------------------
# done
# ---------------------------------------------------------------------------
echo
# Reports what step 6 FOUND, not what it attempted. `[ "$SERVICE" = 1 ]` was the
# test, so a machine where the service demonstrably failed to start was still told
# "AgentOS is running" — the exact shape of lie this installer's step 5 exists to
# prevent, printed by the last line of the same script.
if [ -n "$RUNNING" ]; then
  ok "Bento is running."
  screen_show "Bento is installed" "It opens on this screen in a moment." "" "http://127.0.0.1:${PORT}/"
  # The install page hands over to the screen's own kiosk (its profile, the mic, the voice),
  # which the autostart opens at every start after this one.
  if [ "$PISCREEN" = page ] && [ -f "$HOME/.config/autostart/bento-screen.desktop" ]; then
    sleep 4
    kill "$(cat "$PISCREEN_DIR/pid" 2>/dev/null)" 2>/dev/null || true
    setsid uv run bento screen run >/dev/null 2>&1 </dev/null &
  fi
elif [ "$SERVICE" = 1 ]; then
  ok "Bento is installed, and not running yet."
else
  ok "Bento is installed (nothing was started — --no-service)."
fi
# ONE next step, not eight.
#
# The old ending printed seven `bento …` lines and a passphrase incantation, all at
# the same weight, to somebody who had just watched five minutes of log scroll past.
# Every one of them was true and none of them was the answer to "what do I do now?"
# — which on a machine that has never been set up is exactly one thing. The rest of
# the catalogue is one command away and now says so in one line.
echo
# Somebody at a screen is sent to the page, which is where three questions finish it; a machine
# with no screen is finished right here.
AT_SCREEN=""
if [ "$(uname -s)" = Darwin ] || [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then [ -n "${SSH_CONNECTION:-}" ] || AT_SCREEN=1; fi
if [ -n "$RUNNING" ] && [ -n "$AT_SCREEN" ]; then
  printf '\033[1m▲ next:  open http://%s:%s\033[0m   Three questions and it is yours\n' "$PROBE_HOST" "$PORT"
  echo "   or here in the terminal:  bento setup"
else
  printf '\033[1m▲ next:  bento setup\033[0m   Three questions and it is yours\n'
  if [ -n "$RUNNING" ]; then echo "   or open the desktop:  http://${PROBE_HOST}:${PORT}"; fi
fi
if [ -n "$RUNNING" ]; then
  # The address that will actually work from the laptop this was typed on. `bento
  # remote` already computes it (it knows the interfaces and the port); reprinting
  # its answer is how the two never disagree.
  if [ -n "$REMOTE_ON" ]; then
    uv run bento remote 2>/dev/null \
      | sed -n 's|^  reach:   |   from another device:  |p'
    if [ -n "$REMOTE_WHO" ]; then
      echo "   sign in as:  $REMOTE_WHO"
    else
      echo "   sign in with:  the passphrase you just chose"
    fi
  fi
else
  echo "   start it first:  bento service start"
fi
echo
echo "   everything else:  bento help"
if [ -z "$REMOTE_ON" ]; then
  # Printed, never done — widening this is the user's decision and it needs a
  # passphrase they choose. Asked for above when there was somebody to ask.
  echo "   reach it from your phone:  bento remote --on"
fi
# Last, and on its own, because every `bento …` line above is unreachable until it is
# done — so it reads as the step that unlocks the rest, which is what it is. A script
# cannot put a directory on the PATH of the shell that ran it: the export happens in a
# child process and dies with it. So this really is the user's step, and the job here
# is to make it one line they can paste, naming the file their own shell reads.
if [ -n "$SOURCE_ME" ]; then
  echo
  printf '\033[36m▲ one step left — this shell has not got `bento` on its PATH yet:\033[0m\n'
  printf '\033[1m     source %s\033[0m\n' "$SOURCE_ME"
  echo "   (or just open a new terminal — new shells will pick it up by themselves)"
fi

if [ -n "$GAPS" ]; then
  echo
  warn "worth knowing:"
  printf '%s\n' "$GAPS"
fi
