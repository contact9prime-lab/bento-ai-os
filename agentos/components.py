"""Optional components — what AgentOS can't ship but the user can add.

The desktop package deliberately bundles only permissive (MIT/Apache/BSD)
software; see packaging/audit-licenses.sh. Some genuinely useful pieces are
GPL, snap-only, or simply optional — those live here as a catalog the UI can
offer: each entry says what it unlocks, what licence it carries, and how it
would be installed. Nothing installs without the user saying yes to exactly
that, licence in view.

Capabilities link back here: when a control is greyed out, its `component`
field names the catalog entry whose installation would light it up.

Installation itself needs root. In order of least friction:
  1. passwordless sudo (developer machines)         -> run it
  2. pkexec (polkit prompt, hosted desktop)         -> run it, user authenticates
  3. neither                                        -> hand back the exact command
The command is always returned too, so the UI can show what was (or should be)
run — no invisible system changes.

PACKAGE NAMES ARE PER DISTRO, AND THAT IS NOT OPTIONAL
======================================================
This catalogue used to hold one spelling per component — the Debian one — and
`install_command` prefixed it with `apt-get install -y` unconditionally. On
Fedora or Arch that produced a command that cannot run, shown in a consent
dialog as though it were the truth, and `install.sh` skipped its whole
dependency step behind `command -v apt-get` so those users were offered nothing
at all. Every entry now carries a `packages` map keyed by distro family (see
osdetect.py), and a component with no spelling for the running family says so
instead of inventing one.

The non-Debian names are best effort, and the design accounts for that: what
decides whether a component is present is always its own `detect()` probe, never
the package name. A wrong name therefore fails loudly at install time with the
package manager's own error, and can never report success it did not achieve.
"""

from __future__ import annotations

import asyncio
import os
import shutil

from . import osdetect

#: Distro families this catalogue has package names for. Anything else is told
#: plainly that it has none — see `catalog()`.
FAMILIES = ("debian", "rhel", "arch", "suse")


def _same(name: str) -> dict:
    """Shorthand for the common case: identical package name everywhere."""
    return {f: name for f in FAMILIES}


# id -> what it is. `licence` is shown in the consent dialog. `method` is
# "system" (the distro's own package manager), "snap" or "script". `detect`
# returns True when the component is already present. `group` is how the
# installer sorts it: "required" for the session to work at all, "recommended"
# for a desktop that behaves like one, "optional" for the rest.
CATALOG: dict[str, dict] = {
    # ---- the session cannot exist without these -----------------------------
    "compositor": {
        "packages": _same("sway swaybg foot"),
        "method": "system", "licence": "MIT",
        "group": "required", "for_session": True,
        "title": "Compositor engine (sway)",
        "unlocks": "The Wayland compositor Bento drives when it IS the desktop, "
                   "the wallpaper layer, and a terminal to fall back to. Without "
                   "this there is no Bento session to log into at all.",
        "detect": lambda: bool(shutil.which("sway")),
    },
    "session-ui": {
        "packages": {
            # python3-gi-cairo is the PyGObject<->cairo foreign-type bridge, and
            # python3-gi does NOT pull it in. Leaving it out is what made the
            # shell host start, die on its first strut, and take the login with
            # it — a black screen with no greeter.
            "debian": ("python3-gi python3-gi-cairo gir1.2-gtk-3.0 "
                       "gir1.2-gtklayershell-0.1 gir1.2-webkit2-4.1"),
            "rhel": "python3-gobject python3-cairo gtk3 gtk-layer-shell webkit2gtk4.1",
            "arch": "python-gobject python-cairo gtk3 gtk-layer-shell webkit2gtk-4.1",
            "suse": ("python3-gobject python3-gobject-cairo python3-cairo gtk3 "
                     "gtk-layer-shell typelib-1_0-WebKit2-4_1"),
        },
        "method": "system",
        "licence": "MIT (gtk-layer-shell), LGPL-2.1+ (GTK, WebKitGTK)",
        "group": "required", "for_session": True,
        "title": "Native desktop surface (session UI)",
        "unlocks": "Draws the Bento desktop as a real Wayland layer-shell "
                   "surface instead of a browser window, so application windows "
                   "stack above it normally and the menu bar and dock cannot be "
                   "covered. Without it the session falls back to a Chromium "
                   "window, which works but has to fake the stacking order.",
        "detect": lambda: _sui_available(),
    },
    "chromium": {
        "packages": _same("chromium"),
        "method": "snap", "licence": "BSD-3-Clause and others",
        "group": "required", "for_session": True,
        "title": "Desktop shell renderer (fallback)",
        "unlocks": "Draws the Bento desktop when the native surface above is "
                   "unavailable. Any chromium-family browser works; this is the "
                   "open-source one.",
        "detect": lambda: _has_renderer(),
    },

    # ---- a desktop that behaves like a desktop ------------------------------
    "swaylock": {
        "packages": _same("swaylock swayidle"),
        "method": "system", "licence": "MIT",
        "group": "recommended", "for_session": True,
        "title": "Screen lock",
        "unlocks": "Locking and idle timeout in the Bento session.",
        "detect": lambda: bool(shutil.which("swaylock")),
    },
    "grim": {
        "packages": _same("grim slurp"),
        "method": "system", "licence": "MIT",
        "group": "recommended", "for_session": True,
        "title": "Screenshots",
        "unlocks": "Screen and region capture in the Bento session.",
        "detect": lambda: bool(shutil.which("grim")),
    },
    "portals": {
        "packages": _same("xdg-desktop-portal xdg-desktop-portal-wlr "
                          "xdg-desktop-portal-gtk"),
        "method": "system", "licence": "MIT and LGPL-2.1+",
        "group": "recommended", "for_session": True,
        "title": "Screen sharing & native file dialogs",
        "unlocks": "\"Share your screen\" in a browser call, and the system file "
                   "picker that snaps and Flatpaks open. Without these the "
                   "button is there and nothing happens.",
        "detect": lambda: _portal_present(),
    },
    "wl-clipboard": {
        "packages": _same("wl-clipboard"),
        "method": "system", "licence": "GPL-3.0+",
        "group": "recommended", "for_session": True,
        "title": "Clipboard bridge",
        "unlocks": "Copy and paste between Bento and native Wayland apps.",
        "detect": lambda: bool(shutil.which("wl-copy")),
    },
    "network-manager": {
        "packages": {"debian": "network-manager", "rhel": "NetworkManager",
                     "arch": "networkmanager", "suse": "NetworkManager"},
        "method": "system", "licence": "GPL-2.0+",
        "group": "recommended", "for_session": False,
        "title": "Network management",
        "unlocks": "Wifi scanning and joining, connection management.",
        "detect": lambda: bool(shutil.which("nmcli")),
    },
    "udiskie": {
        "packages": _same("udiskie"),
        "method": "system", "licence": "MIT",
        "group": "recommended", "for_session": True,
        "title": "Removable media",
        "unlocks": "Plug in a USB stick or SD card and it mounts by itself, "
                   "the way it does on every other desktop.",
        "detect": lambda: bool(shutil.which("udiskie")),
    },

    # ---- everything else ----------------------------------------------------
    "wayvnc": {
        "packages": _same("wayvnc"),
        "method": "system", "licence": "ISC",
        "group": "optional", "for_session": True,
        "title": "Interactive remote control",
        "unlocks": "Use native apps from another device — a real VNC server for "
                   "the Bento compositor, streaming the screen and sending your "
                   "clicks and keys back. Bento starts it on loopback only, "
                   "because wayvnc ships with no password.",
        "detect": lambda: bool(shutil.which("wayvnc")),
    },
    "novnc": {
        "packages": _same("novnc"),
        "method": "system", "licence": "MPL-2.0",
        "group": "optional", "for_session": True,
        "title": "Remote Desktop in a browser",
        "unlocks": "Use the real screen — native apps included — from a phone or "
                   "any browser, with no VNC app to install. Bento relays it "
                   "over its own authenticated connection, so the VNC port stays "
                   "on 127.0.0.1 and nothing new is exposed to the network.",
        "detect": lambda: _novnc_present(),
    },
    "sandbox": {
        # The one extra that changes what every agent may do without asking. The install line
        # never offered it (only the .deb recommended it), so a new Linux machine asked before
        # each command and a second account could run nothing at all.
        "packages": _same("bubblewrap"),
        "method": "script", "argv": lambda: _sandbox_argv(),
        "licence": "LGPL-2.0+",
        "group": "recommended", "for_session": False,
        "title": "Sandbox for commands (bubblewrap)",
        "unlocks": "Keeps the commands your agents run inside your Bento folder. Without it each "
                   "command asks you first, and a second account can't run programs. On Ubuntu "
                   "23.10 and newer it also adds the AppArmor rule that lets it start.",
        "detect": lambda: _sandbox_works(),
    },
    "ffmpeg": {
        "packages": _same("ffmpeg"),
        "method": "system",
        # Upstream FFmpeg's core is LGPL-2.1+, but every distro's `ffmpeg` binary
        # is built with GPL components (x264 and friends) and ships as GPL. State
        # the thing the user would actually install, not the more comfortable
        # upstream answer.
        "licence": "GPL-2.0+ (distro build; upstream core LGPL-2.1+)",
        "group": "optional", "for_session": False,
        "title": "Media processing (ffmpeg)",
        "unlocks": "Measuring, thumbnailing, trimming, joining and re-framing video "
                   "and audio on this machine. Without it Bento can still receive, "
                   "keep and play media that a service generated — it just cannot "
                   "look inside it or cut it locally. On RHEL/Fedora this package "
                   "comes from RPM Fusion, which has to be enabled first.",
        "detect": lambda: bool(shutil.which("ffmpeg")),
    },
    "espeak-ng": {
        "packages": _same("espeak-ng"),
        "method": "system", "licence": "GPL-3.0+",
        "group": "optional", "for_session": False,
        "title": "Voices on this computer (espeak-ng)",
        "unlocks": "Lets the \"This computer\" voice engine speak on Linux, offline and "
                   "free, with a different voice for each agent. A Mac already has `say`, "
                   "and Windows its own speech; the cloud voices need no install.",
        "detect": lambda: bool(shutil.which("espeak-ng") or shutil.which("espeak")),
    },
    # A voice that sounds like a person, for a reel's narrator and for the agents (naturalvoice.py).
    # Asked for, never shipped: 350 MB, and the library carries espeak-ng's pronunciation (GPL-3.0).
    "natural-voice": {
        "packages": {}, "method": "script",
        "licence": "Apache-2.0 (the Kokoro voices and sherpa-onnx), with espeak-ng's pronunciation rules inside (GPL-3.0)",
        "group": "optional", "for_session": False, "needs_root": False,
        "title": "Natural voices (Kokoro)",
        "unlocks": "38 voices that sound like people, women and men, American, British, Hindi, Spanish, "
                   "French, Italian and Portuguese. They read your reels aloud and can be your "
                   "agents' voices. Free, and nothing you write leaves this computer. About "
                   "350 MB in your home folder.",
        "argv": lambda: [] if _voiceprint_missing() else ["sh", "-c", _natural_script()],
        "detect": lambda: _natural_ready(),
        "why_unavailable": lambda: _voiceprint_missing().replace("the model", "the voices"),
    },
    # Speech to text on this machine: the kiosk and the wake word without sending a
    # voice anywhere. MIT (code and the Whisper weights), so it could be shipped, but it
    # is a native build plus a ~148 MB model, and a machine with a voice key does not
    # need it: offered at the voice step of setup, never installed by default. Debian
    # packages it only in unstable today, so on Linux it is built from source in the
    # person's own home (~/.local); a Mac uses Homebrew's formula.
    "whisper-cpp": {
        "packages": {}, "method": "script", "licence": "MIT (whisper.cpp and the Whisper model)",
        "group": "optional", "for_session": False, "needs_root": False,
        "title": "Understanding speech on this machine (whisper.cpp)",
        "unlocks": "The kiosk and the wake word understand you without sending your voice "
                   "anywhere, and without a key. Builds whisper.cpp in your home folder (or "
                   "uses Homebrew on a Mac) and downloads its base model, about 150 MB. On a "
                   "Raspberry Pi the build takes a few minutes.",
        "argv": lambda: [] if _whisper_missing() else ["sh", "-c", WHISPER_SCRIPT],
        "detect": lambda: _whisper_ready(),
        "why_unavailable": lambda: _whisper_missing(),
    },
    # A voice print (voiceprint.py): the speaker model that lets only an enrolled voice wake
    # the screen. Asked for, never shipped: the library goes into a folder of its own under
    # the person's home (never into Bento's environment, which `uv sync` would empty again).
    "voice-print": {
        "packages": {}, "method": "script",
        "licence": "Apache-2.0 (sherpa-onnx and the 3D-Speaker CAM++ model)",
        "group": "optional", "for_session": False, "needs_root": False,
        "title": "Voice prints: only your voice wakes it (speaker model)",
        "unlocks": "Lets each person record their voice so the screen ignores the wake word "
                   "from voices it does not know. Runs on this machine; nothing is sent "
                   "anywhere. Installs a speech library and a 28 MB model in your home "
                   "folder, about 70 MB together. It filters who can wake the screen; it "
                   "never signs anybody in.",
        "argv": lambda: [] if _voiceprint_missing() else ["sh", "-c", _voiceprint_script()],
        "detect": lambda: _voiceprint_ready(),
        "why_unavailable": lambda: _voiceprint_missing(),
    },
    # Training a small language model (slm.py): PyTorch and the Hugging Face libraries, in a
    # Python environment of their own. Asked for, never shipped: it is gigabytes, and Bento's
    # own environment is emptied of anything extra by every `uv sync`.
    "train-stack": {
        "packages": {}, "method": "script",
        "licence": "BSD-3-Clause (PyTorch), Apache-2.0 (transformers, peft, accelerate, safetensors, sentencepiece)",
        "group": "optional", "for_session": False, "needs_root": False,
        "title": "Training your own small models (PyTorch and LoRA)",
        "unlocks": "Lets the Train app and bento train fine-tune a small open language model on "
                   "this machine. Installs PyTorch and the Hugging Face libraries in a folder of "
                   "their own in your home: about 1 GB on a Mac, 5 GB or more on Linux, where "
                   "PyTorch brings NVIDIA's libraries. Base models are downloaded from the "
                   "Hugging Face Hub the first time each is used.",
        "argv": lambda: [] if _train_missing() else ["sh", "-c", _train_script()],
        "detect": lambda: _train_ready(),
        "why_unavailable": lambda: _train_missing(),
    },
    # The screen of a machine with no desktop (Raspberry Pi OS Lite): cage runs one
    # full-screen app, Chromium on the kiosk, from `bento screen on` (screen.py).
    "cage": {
        "packages": _same("cage"),
        "method": "system", "licence": "MIT",
        "group": "optional", "for_session": False,
        "title": "Bento on a screen with no desktop (cage)",
        "unlocks": "Draws Bento full screen on a machine with no desktop, like Raspberry Pi "
                   "OS Lite, so a screen plugged into it shows the Office and listens.",
        "detect": lambda: bool(shutil.which("cage")),
    },
    "alsa-utils": {
        "packages": _same("alsa-utils"),
        "method": "system", "licence": "GPL-2.0+",
        "group": "optional", "for_session": False,
        "title": "Recording from a terminal (alsa-utils)",
        "unlocks": "Lets `bento setup` and `bento face test` record your voice over SSH to "
                   "check the wake word. The screen records by itself and does not need it.",
        "detect": lambda: _has_recorder(),
    },
    "ddcutil": {
        "packages": _same("ddcutil"),
        "method": "system", "licence": "GPL-2.0+",
        "group": "optional", "for_session": False,
        "title": "External monitor brightness",
        "unlocks": "Brightness control for desktop monitors over DDC/CI "
                   "(machines without an internal backlight).",
        "detect": lambda: bool(shutil.which("ddcutil")),
    },
    "power-profiles-daemon": {
        "packages": _same("power-profiles-daemon"),
        "method": "system", "licence": "GPL-3.0+",
        "group": "optional", "for_session": False,
        "title": "Power profiles",
        "unlocks": "Switch between power-saver, balanced and performance modes.",
        "detect": lambda: bool(shutil.which("powerprofilesctl")),
    },
    "wmctrl": {
        "packages": _same("wmctrl"),
        "method": "system", "licence": "GPL-2.0+",
        "group": "optional", "for_session": False,
        "title": "X11 window control",
        "unlocks": "See and control native windows when running hosted on an "
                   "X11 desktop.",
        "detect": lambda: bool(shutil.which("wmctrl")),
    },
    "app-windows": {
        "packages": {"debian": "xvfb xdotool", "rhel": "xorg-x11-server-Xvfb xdotool",
                     "arch": "xorg-server-xvfb xdotool", "suse": "xorg-x11-server-Xvfb xdotool"},
        "method": "system", "licence": "MIT (Xvfb), BSD-3-Clause (xdotool)",
        "group": "optional", "for_session": False,
        "title": "Native apps in a window",
        "unlocks": "Opens an installed app inside a Bento window that you and your agent can "
                   "both use, from this screen or a phone. Needs ffmpeg too.",
        "detect": lambda: bool(shutil.which("Xvfb") and shutil.which("xdotool")),
    },
    "wtype": {
        "packages": _same("wtype"),
        "method": "system", "licence": "MIT",
        "group": "optional", "for_session": False,
        "title": "Typing into Wayland apps",
        "unlocks": "Lets native apps in a window take your keyboard on a Wayland-only machine "
                   "(with sway and grim).",
        "detect": lambda: bool(shutil.which("wtype")),
    },
    "upower": {
        "packages": _same("upower"),
        "method": "system", "licence": "GPL-2.0+",
        "group": "optional", "for_session": False,
        "title": "Battery status",
        "unlocks": "Battery level and charging state.",
        "detect": lambda: bool(shutil.which("upower")),
    },
    "wlsunset": {
        "packages": _same("wlsunset"),
        "method": "system", "licence": "MIT",
        "group": "optional", "for_session": True,
        "title": "Night light",
        "unlocks": "Warms the screen after dark (System Settings → Displays).",
        "detect": lambda: bool(shutil.which("wlsunset")),
    },
    "playerctl": {
        "packages": _same("playerctl"),
        "method": "system", "licence": "LGPL-3.0+",
        "group": "optional", "for_session": False,
        "title": "Media keys",
        "unlocks": "Play/pause, next and previous keys control whatever is "
                   "playing, in any app.",
        "detect": lambda: bool(shutil.which("playerctl")),
    },
    "printing": {
        "packages": {"debian": "cups system-config-printer",
                     "rhel": "cups system-config-printer",
                     "arch": "cups system-config-printer",
                     "suse": "cups"},
        "method": "system", "licence": "Apache-2.0",
        "group": "optional", "for_session": False,
        "title": "Printers",
        "unlocks": "Discovering and printing to network and USB printers.",
        "detect": lambda: bool(shutil.which("lpstat")),
    },
    # Without one of these there is no local model at all, and AgentOS falls back
    # to asking for a cloud API key — which is a worse first run for someone who
    # installed a private, self-hosted OS. Offered, never assumed: it is a real
    # system change and the licence is stated like everything else here.
    "ollama": {
        "packages": {}, "method": "script", "licence": "MIT",
        "group": "recommended", "for_session": False,
        "title": "Ollama (local models)",
        "unlocks": "Running models on this machine — private, free, no API key. "
                   "Bento uses it for chat, embeddings and app building. "
                   "Installs the official Ollama service (llama.cpp underneath).",
        "argv": lambda: ["sh", "-c", "curl -fsSL https://ollama.com/install.sh | sh"],
        "detect": lambda: bool(shutil.which("ollama")),
    },
    # No separate llama.cpp entry on purpose: it is what Ollama runs underneath,
    # and it is packaged only on Arch — an entry absent on three of the four
    # families we claim to support is the silent gap
    # test_every_component_has_a_name_for_every_supported_family exists to catch.
    # WhatsApp without Meta. Two reasons this is offered rather than shipped, and
    # neither is licensing — Baileys is MIT and would pass the audit:
    #
    #  1. It is a Node runtime plus ~30 MB of dependencies for one channel. An OS
    #     that installs that on every machine in case somebody wants WhatsApp is
    #     not local-first, it is just heavy.
    #  2. It is UNOFFICIAL. It works by emulating a linked WhatsApp Web device, and
    #     accounts have been banned for automating on it. That is a decision only
    #     the account's owner can take, so it is stated in `unlocks` and shown on
    #     the consent screen before anything installs — not buried in a doc.
    #
    # The official Cloud API path stays available for anyone who wants a supported,
    # business-grade integration and is willing to pay its setup cost.
    # ---- executors: the brains this machine can answer with -----------------
    # Offered here rather than assumed, for the same reason as everything else in
    # this catalogue: nothing installs without the licence and the exact command
    # in view. OpenClaw is deliberately absent — AgentOS detects and uses it if
    # you have it, but it does not ship an installer it cannot state truthfully,
    # and an install button that runs a guess is a dead button.
    "claude-code": {
        "packages": {}, "method": "script", "licence": "proprietary (Anthropic)",
        "group": "optional", "for_session": False, "needs_root": False,
        "title": "Claude Code (engine)",
        "unlocks": "Answer with Anthropic's Claude Code instead of the built-in "
                   "agent — in chat, in App Studio and in flows. It signs in with "
                   "your Claude subscription; Bento never passes it an API key.",
        "argv": lambda: _claude_code_argv(),
        "detect": lambda: _executor_installed("claude-code"),
        "why_unavailable": lambda: (
            "" if (shutil.which("curl") or shutil.which("npm")) else
            "curl is not installed, and the Claude Code installer needs it."),
    },
    "hermes": {
        "packages": {}, "method": "script", "licence": "MIT",
        "group": "optional", "for_session": False, "needs_root": False,
        "title": "Hermes (engine)",
        "unlocks": "Answer with Nous Research's self-hosted assistant instead of "
                   "the built-in agent. It brings its own model configuration and "
                   "its own credentials, in ~/.hermes — Bento neither reads nor "
                   "writes them. Clones the repository and builds its own "
                   "virtualenv (a few minutes, one-time).",
        "argv": lambda: _hermes_argv(),
        "detect": lambda: _executor_installed("hermes"),
        "why_unavailable": lambda: (
            "" if (shutil.which("git") and shutil.which("python3")) else
            "git and python3 are needed to build Hermes from source."),
    },
    # Antigravity CLI: Google's official installer script, run as the user (no sudo),
    # landing `agy` in ~/.local/bin where the executor probe already looks.
    "antigravity-cli": {
        "packages": {}, "method": "script", "licence": "proprietary (Google)",
        "group": "optional", "for_session": False, "needs_root": False,
        "title": "Antigravity CLI (engine)",
        "unlocks": "Answer with Google's Antigravity CLI instead of the built-in agent — in "
                   "chat, from the prompt bar and on your phone. It signs in with your "
                   "Google account (run `agy` once); Bento never passes it a key.",
        "argv": lambda: _antigravity_cli_argv(),
        "detect": lambda: _executor_installed("antigravity-cli"),
        "why_unavailable": lambda: (
            "" if shutil.which("curl") else
            "curl is not installed, and the Antigravity CLI installer needs it."),
    },
    # Codex: Apache-2.0 and published on npm, so the command is npm's own — into THIS
    # account's ~/.local (no sudo, no root-owned copy), which puts the binary in
    # ~/.local/bin where the executor probe already looks. Node is never installed for
    # you, the WhatsApp bridge's rule: it is a language runtime.
    "codex": {
        "packages": {}, "method": "script", "licence": "Apache-2.0",
        "group": "optional", "for_session": False, "needs_root": False,
        "title": "Codex CLI (engine)",
        "unlocks": "Answer with OpenAI's Codex CLI instead of the built-in agent — in "
                   "chat, from the prompt bar and on your phone. It signs in with your "
                   "ChatGPT account (run `codex login` once); Bento never passes it a key.",
        "argv": lambda: _npm_user_argv("@openai/codex"),
        "detect": lambda: _executor_installed("codex"),
        "why_unavailable": lambda: (
            "" if _npm() else
            "Node.js (with npm) is not installed. Bento will not install a language "
            "runtime for you — on Debian/Ubuntu: sudo apt install nodejs npm"),
    },
    "whatsapp-bridge": {
        "packages": {}, "method": "script", "licence": "MIT (Baileys)",
        "group": "optional", "for_session": False,
        # `npm install --prefix agentos/wa_bridge` — the user's own files, in a
        # directory AgentOS owns. sudo here would give them a root-owned node_modules.
        "needs_root": False,
        "title": "WhatsApp Web bridge (Baileys)",
        "unlocks": "Message your agent on WhatsApp by scanning a QR code — no Meta "
                   "developer account, no public webhook and no 24-hour reply "
                   "window. UNOFFICIAL: it emulates a linked WhatsApp Web device, "
                   "which WhatsApp does not support and has banned accounts for. "
                   "Prefer a spare number. Needs Node.js and downloads ~60 MB.",
        "argv": lambda: _wa_bridge_argv(),
        "detect": lambda: _wa_bridge_installed(),
        "why_unavailable": lambda: (
            "" if _wa_bridge_npm() else
            "Node.js (with npm) is not installed. Bento will not install a "
            "language runtime for you — on Debian/Ubuntu: sudo apt install nodejs npm"),
    },
    "plymouth-theme": {
        "packages": {}, "method": "script", "licence": "MIT (Bento)",
        "group": "optional", "for_session": True,
        "title": "Branded boot splash",
        "unlocks": "The Bento mark from the first frame of boot — no distro "
                   "splash between power-on and the desktop. Rebuilds the "
                   "initramfs (takes a minute).",
        "detect": lambda: _plymouth_theme_installed(),
    },
}

#: Order the installer and the settings panel present groups in.
GROUPS = ("required", "recommended", "optional")


# Idempotent: a second run finds the binary and the model and does nothing. The model is
# written under a .part name and moved, so an interrupted download is never mistaken for
# a model. Kept in step with hearing.MODEL_DIR and hearing._whisper's search.
WHISPER_SCRIPT = r"""set -e
M="$HOME/.local/share/whisper.cpp/models"
mkdir -p "$M" "$HOME/.local/bin"
if ! command -v whisper-cli >/dev/null 2>&1 && [ ! -x "$HOME/.local/bin/whisper-cli" ]; then
  if command -v brew >/dev/null 2>&1; then
    brew install whisper.cpp
  else
    S="$HOME/.local/src/whisper.cpp"
    if [ -d "$S/.git" ]; then git -C "$S" pull -q --ff-only || true
    else git clone -q --depth 1 https://github.com/ggml-org/whisper.cpp "$S"; fi
    cmake -S "$S" -B "$S/build" -DCMAKE_BUILD_TYPE=Release -DWHISPER_BUILD_TESTS=OFF -DBUILD_SHARED_LIBS=OFF >/dev/null
    cmake --build "$S/build" --config Release --target whisper-cli -j "$(nproc 2>/dev/null || echo 2)"
    ln -sf "$S/build/bin/whisper-cli" "$HOME/.local/bin/whisper-cli"
  fi
fi
if [ ! -s "$M/ggml-base.bin" ]; then
  curl -fL --retry 3 -o "$M/ggml-base.bin.part"     https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-base.bin
  mv "$M/ggml-base.bin.part" "$M/ggml-base.bin"
fi
echo "whisper.cpp is ready"
"""


VOICEPRINT_SCRIPT = r"""set -e
D="__DIR__"
mkdir -p "$D/lib"
if command -v uv >/dev/null 2>&1; then
  uv pip install --quiet --python "__PY__" --target "$D/lib" sherpa-onnx
else
  "__PY__" -m pip install --quiet --target "$D/lib" sherpa-onnx
fi
if [ ! -s "$D/model.onnx" ]; then
  curl -fL --retry 3 -o "$D/model.onnx.part" "__URL__"
  mv "$D/model.onnx.part" "$D/model.onnx"
fi
echo "voice prints are ready"
"""


TRAIN_SCRIPT = r"""set -e
D="__DIR__"
mkdir -p "$D"
PKGS="torch transformers peft accelerate safetensors sentencepiece"
if command -v uv >/dev/null 2>&1; then
  [ -x "$D/venv/bin/python" ] || uv venv --quiet "$D/venv"
  uv pip install --quiet --python "$D/venv/bin/python" $PKGS
else
  [ -x "$D/venv/bin/python" ] || "__PY__" -m venv "$D/venv"
  "$D/venv/bin/python" -m pip install --quiet --upgrade pip
  "$D/venv/bin/python" -m pip install --quiet $PKGS
fi
"$D/venv/bin/python" -I -c "import torch, transformers, peft; print('training is ready: torch', torch.__version__)"
"""


def _train_script() -> str:
    import sys
    from . import slm
    return (TRAIN_SCRIPT.replace("__DIR__", str(slm.stack_dir()).replace('"', ""))
            .replace("__PY__", sys.executable.replace('"', "")))


def _train_ready() -> bool:
    try:
        from . import slm
        return slm.ready()
    except Exception:
        return False


def _train_missing() -> str:
    """'' when this machine can install the training stack, else what it needs first."""
    import platform
    import struct
    if struct.calcsize("P") * 8 == 32:
        return "PyTorch has no build for a 32-bit system."
    if shutil.which("uv"):
        return ""
    try:
        import importlib.util
        if importlib.util.find_spec("venv") is None or importlib.util.find_spec("ensurepip") is None:
            return ("Making a Python environment needs uv, or Python's venv module "
                    "(on Debian: sudo apt install python3-venv).")
    except Exception:
        return "Making a Python environment needs uv or Python's venv module."
    del platform
    return ""


def _voiceprint_script() -> str:
    import sys
    from . import voiceprint
    return (VOICEPRINT_SCRIPT.replace("__DIR__", str(voiceprint.base()).replace('"', ""))
            .replace("__PY__", sys.executable.replace('"', ""))
            .replace("__URL__", voiceprint.MODEL_URL))


NATURAL_SCRIPT = r"""set -e
D="__DIR__"
mkdir -p "$D"
rm -rf "$D/lib.new"
if command -v uv >/dev/null 2>&1; then
  uv pip install --quiet --python "__PY__" --target "$D/lib.new" "sherpa-onnx>=1.12,<2"
else
  "__PY__" -m pip install --quiet --target "$D/lib.new" "sherpa-onnx>=1.12,<2"
fi
if [ ! -s "$D/__MODEL__/voices.bin" ]; then
  curl -fL --retry 3 -o "$D/voices.part" "__URL__"
  "__PY__" -I - "$D/voices.part" "$D/new" "__SHA__" <<'PY'
import hashlib, shutil, sys, tarfile
part, to, sha = sys.argv[1:]
h = hashlib.sha256()
with open(part, "rb") as f:
    for b in iter(lambda: f.read(1 << 20), b""):
        h.update(b)
if h.hexdigest() != sha:
    sys.exit("the download isn't the file it should be, so it was not used")
shutil.rmtree(to, ignore_errors=True)
with tarfile.open(part, "r:bz2") as t:
    t.extractall(to, filter="data") if hasattr(tarfile, "data_filter") else t.extractall(to)
PY
  rm -rf "$D/__MODEL__"
  mv "$D/new/__MODEL__" "$D/__MODEL__"
  rm -rf "$D/new" "$D/voices.part"
fi
rm -rf "$D/lib"
mv "$D/lib.new" "$D/lib"
echo "the natural voices are ready"
"""


def _natural_script() -> str:
    import sys
    from . import naturalvoice as nv
    return (NATURAL_SCRIPT.replace("__DIR__", str(nv.base()).replace('"', "")).replace("__PY__", sys.executable.replace('"', ""))
            .replace("__URL__", nv.MODEL_URL).replace("__SHA__", nv.MODEL_SHA).replace("__MODEL__", nv.MODEL))


def _natural_ready() -> bool:
    try:
        from . import naturalvoice
        return naturalvoice.ready()
    except Exception:
        return False


def _voiceprint_ready() -> bool:
    try:
        from . import voiceprint
        return voiceprint.ready()
    except Exception:
        return False


def _voiceprint_missing() -> str:
    """'' when this machine can install the speaker model, else what it needs first."""
    import sys
    if not shutil.which("curl"):
        return "curl is not installed, and the model is downloaded with it."
    if shutil.which("uv"):
        return ""
    try:
        import importlib.util
        if importlib.util.find_spec("pip") is None:
            return "Installing the speech library needs uv or pip for " + sys.executable + "."
    except Exception:
        return "Installing the speech library needs uv or pip."
    return ""


def _whisper_ready() -> bool:
    try:
        from . import hearing
        return bool(hearing._whisper({})[0])
    except Exception:
        return False


def _whisper_missing() -> str:
    """'' when this machine can build or brew whisper.cpp, else what to install first."""
    if not shutil.which("curl"):
        return "curl is not installed, and the model is downloaded with it."
    if shutil.which("brew"):
        return ""
    need = [n for n, ok in (("git", shutil.which("git")), ("cmake", shutil.which("cmake")),
                            ("a C++ compiler", shutil.which("c++") or shutil.which("g++") or shutil.which("clang++")))
            if not ok]
    if need:
        return ("Building whisper.cpp needs " + ", ".join(need) + ". On Debian or Raspberry Pi OS: "
                "sudo apt install git cmake build-essential")
    return ""


def _has_recorder() -> bool:
    try:
        from . import hearing
        return bool(hearing.recorder())
    except Exception:
        return False


def _executor_installed(eid: str) -> bool:
    from . import executors as execmod
    return bool(execmod.probe(eid).get("installed"))


def _npm() -> str:
    from .mcp_client import _extended_path
    return shutil.which("npm", path=_extended_path()) or ""


def _npm_user_argv(package: str) -> list:
    """`npm install --global --prefix ~/.local <package>` — the command the executor
    catalogue shows (`install_cmd`), as argv. [] without npm, which is how the
    consent screen learns to say "needs Node.js" instead of offering a dead button."""
    npm = _npm()
    if not npm:
        return []
    return [npm, "install", "--global", "--prefix", os.path.expanduser("~/.local"), package]


def _claude_code_argv() -> list:
    """Anthropic's own installer, run as the user — never with sudo.

    It installs into ~/.local/bin under this account and signs in with a Claude
    subscription; a root-owned copy would belong to nobody who uses it.
    """
    from . import executors as execmod
    return ["/bin/bash", "-lc", execmod.INSTALL_CMD]


def _antigravity_cli_argv() -> list:
    """Google's official Antigravity CLI installer, run as the user — never with sudo.

    It installs `agy` into ~/.local/bin under this account and signs in with a Google
    account; a root-owned copy would belong to nobody who uses it.
    """
    from . import executors as execmod
    if not shutil.which("curl"):
        return []
    return ["/bin/bash", "-lc", execmod.ANTIGRAVITY_INSTALL_CMD]


HERMES_DIR = "~/.hermes/hermes-agent"


def _hermes_argv() -> list:
    """Clone Hermes (MIT) and put its CLI on this account's PATH.

    The steps the previous integration documented, kept as one command so the
    consent screen shows exactly what will run: clone, its OWN virtualenv (never
    AgentOS's — Hermes pins its own dependencies), install, symlink.
    """
    repo = "https://github.com/NousResearch/hermes-agent.git"
    d = HERMES_DIR
    return ["/bin/bash", "-lc",
            f"set -e; mkdir -p ~/.hermes ~/.local/bin; "
            f"if [ -d {d}/.git ]; then git -C {d} pull --ff-only; "
            f"else git clone --depth 1 {repo} {d}; fi; "
            f"python3 -m venv {d}/.venv; {d}/.venv/bin/pip install -q -e {d}; "
            f"ln -sf {d}/.venv/bin/hermes ~/.local/bin/hermes"]


def _wa_bridge_installed() -> bool:
    from . import wa_baileys
    return wa_baileys.installed()


def _wa_bridge_npm() -> str:
    from . import wa_baileys
    return wa_baileys.npm_path()


def _wa_bridge_argv() -> list:
    """`npm install` inside the shipped bridge directory — no global installs.

    Returns [] when Node is absent, which is how `unavailable_reason()` learns to
    say "needs Node.js" instead of offering a button that cannot work. Node itself
    is deliberately not auto-installed: it is a language runtime, and silently
    putting one on somebody's machine is exactly the kind of system change the
    privilege ladder exists to prevent.
    """
    from . import wa_baileys
    npm = wa_baileys.npm_path()
    if not npm:
        return []
    return [npm, "install", "--omit=dev", "--no-audit", "--no-fund",
            "--prefix", str(wa_baileys.BRIDGE_DIR)]


def _portal_present() -> bool:
    """The portal binaries live in libexec, not on $PATH."""
    from pathlib import Path
    return any(Path(p).exists() for p in (
        "/usr/libexec/xdg-desktop-portal", "/usr/lib/xdg-desktop-portal",
        "/usr/libexec/xdg-desktop-portal-wlr", "/usr/lib/xdg-desktop-portal-wlr"))


def _plymouth_theme_installed() -> bool:
    from pathlib import Path
    return Path("/usr/share/plymouth/themes/agentos/agentos.plymouth").exists()


def _plymouth_script() -> str:
    from pathlib import Path
    return str(Path(__file__).resolve().parent / "de_assets" / "plymouth" / "install.sh")


def _novnc_present() -> bool:
    from . import remotedesktop
    return bool(remotedesktop.novnc_dir())


def _sui_available() -> bool:
    from . import shellhost
    return shellhost.available()


def _has_renderer() -> bool:
    from . import desktop
    return bool(desktop.find_browser())


def packages_for(comp: dict, family: str = "") -> str:
    """The package names for this family, or '' when none are known."""
    family = family or osdetect.family()
    return (comp.get("packages") or {}).get(family, "")


def _sandbox_works() -> bool:
    from . import tools
    tools._JAIL["mech"] = tools._JAIL["mech"] or None          # a "no" is looked at again: this may be what fixed it
    return bool(tools.sandbox_mechanism())


#: Ubuntu lets only a program with a rule make the namespaces a sandbox is built on (ownbrowser.py has the browser's).
BWRAP_RULE = ("abi <abi/4.0>,\ninclude <tunables/global>\n\nprofile bento-sandbox /usr/bin/bwrap flags=(unconfined) {\n"
              "  userns,\n\n  include if exists <local/bento-sandbox>\n}\n")
BWRAP_RULE_FILE = "/etc/apparmor.d/bento-sandbox"


def _sandbox_argv() -> list[str]:
    """The distribution's own package, then the rule where this machine wants one."""
    import shlex
    from . import ownbrowser
    pkgs = packages_for(CATALOG["sandbox"])
    get = osdetect.install_argv(pkgs) if pkgs and not shutil.which("bwrap") else []
    if not get and not shutil.which("bwrap"):
        return []
    if not ownbrowser.userns_restricted() or os.path.exists(BWRAP_RULE_FILE):
        return get
    rule = f"printf '%s' {shlex.quote(BWRAP_RULE)} > {BWRAP_RULE_FILE} && apparmor_parser -r {BWRAP_RULE_FILE}"
    return ["sh", "-c", (shlex.join(get) + " && " if get else "") + rule]


def install_argv(comp: dict) -> list[str]:
    """Exact argv that installs this component here, or [] if we cannot say.

    argv, not a string, so nothing is ever assembled by shell concatenation.
    """
    if comp["method"] == "script":
        # An entry may bring its own installer; the boot splash is the one that
        # ships a script inside AgentOS.
        if comp.get("argv"):
            return list(comp["argv"]())
        return ["sh", _plymouth_script()]
    if comp["method"] == "snap" and shutil.which("snap"):
        pkg = packages_for(comp) or (comp.get("packages") or {}).get("debian", "")
        return ["snap", "install", pkg] if pkg else []
    pkgs = packages_for(comp)
    return osdetect.install_argv(pkgs) if pkgs else []


def install_command(comp: dict) -> str:
    """The same thing as a copy-pasteable string, or '' when unavailable."""
    return " ".join(install_argv(comp))


def unavailable_reason(comp: dict) -> str:
    """Why this component cannot be installed here — an honest sentence, or ''.

    A missing capability must report why plus what would fix it, never a dead
    control. That rule applies to the installer itself.
    """
    if install_argv(comp):
        return ""
    # A component may know its own reason better than the package machinery can
    # guess. Without this, "needs Node.js" comes out as "no debian-family package
    # name is known for this component" — true, and useless.
    own = comp.get("why_unavailable")
    if callable(own):
        try:
            said = (own() or "").strip()
            if said:
                return said
        except Exception:
            pass
    d = osdetect.detect()
    # The OS-level reason outranks every package-level one. Telling a macOS user
    # "no macos-family package name is known for this component" is technically
    # true and useless; the fact that matters is that the session is Linux-only.
    if d["os"] != "linux":
        return d["why"] or f"not available on {d['pretty']}"
    if comp["method"] == "snap" and not shutil.which("snap") and not packages_for(comp):
        return "needs snapd, which is not installed"
    if not d["family"]:
        return d["why"] or f"Bento has no package name for {d['pretty']}"
    if not packages_for(comp):
        return f"no {d['family']}-family package name is known for this component"
    if not d["manager"]:
        return d["why"] or "no usable package manager was found"
    return "cannot be installed automatically here"


def catalog(session_only: bool = False) -> list[dict]:
    """Every entry, resolved for THIS machine.

    `package` and `command` are what would actually run here — not a Debian
    command shown to a Fedora user. `available` is False with a `reason` when
    this machine has no way to install the thing, so the UI can say why rather
    than offering a button that cannot work.
    """
    d = osdetect.detect()
    out = []
    for cid, c in CATALOG.items():
        if session_only and not c.get("for_session"):
            continue
        argv = install_argv(c)
        out.append({
            "id": cid, "title": c["title"],
            "package": packages_for(c) or c.get("packages", {}).get("debian", ""),
            "method": c["method"],
            "manager": ("snap" if argv[:1] == ["snap"] else
                        "script" if c["method"] == "script" else d["manager"]),
            "licence": c["licence"], "unlocks": c["unlocks"],
            "group": c.get("group", "optional"),
            "for_session": bool(c.get("for_session")),
            "installed": bool(c["detect"]()),
            "available": bool(argv),
            "reason": unavailable_reason(c),
            # `sudo` only where root is genuinely needed. The installer at the
            # bottom of this file has always honoured needs_root; this string —
            # the one on the consent screen and the one people copy-paste — did
            # not, so every user-scoped component was shown a command that would
            # install it into root's account instead of theirs. Showing the wrong
            # command is worse than showing none: the whole point of putting it in
            # view is that it is what will run.
            "command": ((f"sudo {' '.join(argv)}" if c.get("needs_root", True)
                         else " ".join(argv)) if argv else ""),
        })
    order = {g: i for i, g in enumerate(GROUPS)}
    out.sort(key=lambda r: (order.get(r["group"], 9), r["title"]))
    return out


def missing(session_only: bool = True, groups: tuple = ("required",)) -> list[dict]:
    """What is not installed yet — the installer's worklist."""
    return [r for r in catalog(session_only=session_only)
            if not r["installed"] and r["group"] in groups]


async def _run(argv: list[str], timeout: float) -> tuple[int, str]:
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT)
    except FileNotFoundError:                    # a machine with no sudo at all: a container, a small Debian
        return 127, f"{argv[0]} isn't on this machine"
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        return 1, "timed out"
    return proc.returncode or 0, out.decode(errors="replace")


async def refresh_index() -> tuple[bool, str]:
    """Refresh the package index where the family needs it before installing.

    On Debian this is the single most common cause of "package not found" on a
    machine that has been switched off for a while. Best effort: a failure here
    is reported but never blocks the install attempt itself.
    """
    argv = osdetect.detect()["refresh_argv"]
    if not argv:
        return True, ""
    root = hasattr(os, "geteuid") and os.geteuid() == 0
    rc = 0 if root else (await _run(["sudo", "-n", "true"], 10))[0]
    prefix = [] if root else ["sudo", "-n"] if rc == 0 else (["pkexec"] if shutil.which("pkexec") else [])
    if not prefix and not root:
        return False, "no root access to refresh the package index"
    rc, out = await _run(prefix + argv, 300)
    return rc == 0, ("" if rc == 0 else out[-300:])


async def install(component_id: str) -> dict:
    """Install one catalog entry. Only ever called after explicit user consent.

    Returns {ok, message, command, needs_terminal} — `command` is always the
    exact thing run or to run, so nothing changes invisibly.
    """
    # However this ends, the machine may look different afterwards and the
    # executor probes are cached for five minutes. A panel that still says "not
    # installed" right after installing it is the same dead end the offer exists
    # to remove — so the cache is dropped on the way OUT, whichever return it is.
    try:
        return await _install(component_id)
    finally:
        try:
            from . import executors as _exec
            _exec.forget_probes()
        except Exception:
            pass


async def _install(component_id: str) -> dict:
    comp = CATALOG.get(component_id)
    if not comp:
        return {"ok": False, "message": f"unknown component '{component_id}'",
                "command": "", "needs_terminal": False}
    if comp["detect"]():
        return {"ok": True, "message": "already installed", "command": "",
                "needs_terminal": False}

    argv = install_argv(comp)
    if not argv:
        # Nothing to run, and saying "failed" would be a lie — this machine
        # simply has no route to it. Say which, and stop.
        return {"ok": False, "needs_terminal": False, "command": "",
                "message": f"{comp['title']} cannot be installed here: "
                           f"{unavailable_reason(comp)}."}

    cmd = " ".join(argv)

    # Some installs are the user's own files, and asking for root is not merely
    # unnecessary — it is wrong. The WhatsApp bridge is `npm install --prefix` into a
    # directory inside AgentOS itself; the ladder below tried `sudo -n`, could not get
    # it, and handed back `sudo npm install …`, which the card showed as a bare
    # "install failed". Following that suggestion would have left a root-owned
    # node_modules in the user's own tree for a command that never needed root.
    #
    # Opt IN, defaulting to root, so a new entry cannot quietly lose its escalation:
    # a missing flag on something that installs a system package is a failed install,
    # while a missing flag here was a wrongly-refused one.
    if not comp.get("needs_root", True):
        rc, out = await _run(argv, 900)
        if rc == 0 and comp["detect"]():
            _refresh_platform()
            return {"ok": True, "message": f"{comp['title']} installed.",
                    "command": cmd, "needs_terminal": False}
        # No terminal hand-back: there is no privileged command to hand back, and
        # printing one would send the user to do the wrong thing as root.
        return {"ok": False, "needs_terminal": False, "command": cmd,
                "message": out[-400:].strip() or f"{comp['title']} did not install."}

    manual = {"ok": False, "needs_terminal": True, "command": f"sudo {cmd}",
              "message": "Root access is needed — run this in the Terminal:"}

    # 1) root already, or passwordless sudo
    root = hasattr(os, "geteuid") and os.geteuid() == 0
    rc = 0 if root else (await _run(["sudo", "-n", "true"], 10))[0]
    if rc == 0:
        rc, out = await _run((argv if root else ["sudo", "-n"] + argv), 900)
        if rc == 0 and comp["detect"]():
            _refresh_platform()
            return {"ok": True, "message": f"{comp['title']} installed.",
                    "command": f"sudo {cmd}", "needs_terminal": False}
        return {**manual, "message": out[-400:] or manual["message"]}

    # 2) polkit prompt (hosted desktops have an auth agent)
    if shutil.which("pkexec"):
        rc, out = await _run(["pkexec"] + argv, 900)
        if rc == 0 and comp["detect"]():
            _refresh_platform()
            return {"ok": True, "message": f"{comp['title']} installed.",
                    "command": f"pkexec {cmd}", "needs_terminal": False}
        if rc in (126, 127):     # dismissed the prompt / no agent
            return manual
        return {**manual, "message": out[-400:] or manual["message"]}

    # 3) hand the command back
    return manual


def _refresh_platform():
    """A new binary can flip capabilities — re-probe so the UI un-greys."""
    try:
        from .platform import get_platform
        get_platform(refresh=True)
    except Exception:
        pass
    try:
        from . import shellhost
        shellhost.python_with_gi(refresh=True)
    except Exception:
        pass
