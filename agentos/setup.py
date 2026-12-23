"""First-run setup: one shared apply step, driven by the UI wizard, `agentos setup`,
or the TUI's first-launch prompt. Also powers factory reset (Settings → Start fresh)."""

import asyncio

from . import config as cfgmod


#: gradient wallpaper presets the wizard offers in de mode — CSS gradients rendered by
#: the shell's fallback mesh, so choosing one writes config only (never a wallpaper.png)
WALLPAPER_PRESETS = ("aurora", "dusk", "ember", "deep")

#: (provider id, label, default model) for the cloud choice in the model step.
#: The id is a key of cfg["providers"] and the string `providers.chat()` dispatches
#: on. Kept beside `WALLPAPER_PRESETS` rather than inline in the prompt because the
#: browser's version of this step (`OB_CLOUD` in 14b-onboarding.js) is a second copy
#: — the TUI drifting behind the desktop is how `bento setup` over SSH ends up
#: offering three providers while the desktop offers six.
# The model each one offers first comes from the release's catalogue (modelcatalog.py),
# checked against the providers' own pages at every release.
from . import modelcatalog as _mc  # noqa: E402

# The services setup offers, in the brain step's order and words (brainsetup.GUIDE): one list
# for the browser and the terminal, so neither can offer what the other doesn't.
from . import brainsetup as _bs  # noqa: E402

CLOUD_PROVIDERS = tuple((g["id"], _bs.label(g), _mc.default(g["id"])) for g in _bs.GUIDE)


def apply_setup(cfg: dict, choices: dict) -> dict:
    """Apply wizard choices to the live config and (optionally) install autostart.
    choices: {agent_name, autonomy, default_model, providers: {anthropic|openai|openrouter:
    {api_key, model?}}, autostart: bool, open_at_login: bool,
    wallpaper_preset?: str (de mode; stored in cfg['desktop'], the shell renders it —
    no file is written), voice?: bool (TTS; the browser shell also mirrors it into its
    client-side VOICE setting)}
    Returns a report of what happened (shown at the wizard's finish step)."""
    report = {"applied": [], "autostart": None, "boot": None}
    if (choices.get("agent_name") or "").strip():
        cfg["agent_name"] = choices["agent_name"].strip()
        report["applied"].append(f"agent name: {cfg['agent_name']}")
    if choices.get("autonomy") in ("paranoid", "balanced", "full"):
        cfg["autonomy"] = choices["autonomy"]
        report["applied"].append(f"autonomy: {cfg['autonomy']}")
    for prov, pconf in (choices.get("providers") or {}).items():
        if prov not in cfg["providers"] or not isinstance(pconf, dict):
            continue
        key = (pconf.get("api_key") or "").strip()
        if key and not key.startswith("•••"):
            cfg["providers"][prov]["api_key"] = key
            cfg["providers"][prov]["enabled"] = True
            report["applied"].append(f"provider: {prov}")
    if (choices.get("default_model") or "").strip():
        cfg["default_model"] = choices["default_model"].strip()
        report["applied"].append(f"model: {cfg['default_model']}")
    if choices.get("wallpaper_preset") in WALLPAPER_PRESETS:
        cfg.setdefault("desktop", {})["wallpaper_preset"] = choices["wallpaper_preset"]
        report["applied"].append(f"wallpaper: {choices['wallpaper_preset']}")
    if isinstance(choices.get("voice"), bool):
        cfg.setdefault("desktop", {})["voice_tts"] = choices["voice"]
        report["applied"].append(f"voice: {'on' if choices['voice'] else 'off'}")

    if choices.get("autostart"):
        # launcher + platform background service (systemd / LaunchAgent / Startup entry)
        from . import desktop
        try:
            desktop.install(autostart=True, open_at_login=bool(choices.get("open_at_login", True)))
            report["autostart"], report["boot"] = desktop.autostart_report()
        except Exception as e:
            report["autostart"] = f"failed: {type(e).__name__}: {e}"

    cfgmod.mark_setup_complete(cfg)
    return report


def factory_reset(cfg: dict, store) -> None:
    """Back to day one: wipe all data, reset config to defaults, delete the soul.
    The next load shows the wizard (setup_complete=false is written explicitly)."""
    store.factory_reset()
    # The tables are only half of it: every generated image, clip and upload lives
    # as a file under ~/.agentos/assets. Leaving those behind would make "start
    # fresh" a lie about the most personal data on the machine.
    try:
        from . import assets as assetmod
        assetmod.purge_all()
    except Exception:
        pass
    cfgmod.soul_path().unlink(missing_ok=True)
    # Accounts and their homes. "Back to day one" that left three people's private
    # databases on the machine — and left the machine still demanding a sign-in
    # nobody has the password for — would be the most misleading button in the OS.
    try:
        import shutil

        from . import users as usersmod
        for u in usersmod.list_users():
            shutil.rmtree(usersmod.home_for(u["id"]), ignore_errors=True)
        usersmod.registry_path().unlink(missing_ok=True)
        shutil.rmtree(usersmod.shared_root(), ignore_errors=True)
        usersmod.reset_caches()
        usersmod.set_current("")
    except Exception:
        pass
    # and the phones and browsers that were told things: nobody's here now (webpush.py)
    from . import webpush
    for name in (webpush.FILE, webpush.KEY_FILE):
        (cfgmod.AGENTOS_HOME / name).unlink(missing_ok=True)
    # the service key goes with everything it locked for while people were away
    try:
        from . import away
        away.forget_key()
    except Exception:
        pass
    # the locked files are gone or new on purpose, and only this path (loopback + admin) says so
    from . import integrity
    integrity.rebaseline_home()
    # rebuild defaults in place so every live reference (toolbox, scheduler, …) sees them
    import copy
    defaults = copy.deepcopy(cfgmod.DEFAULTS)
    cfg.clear()
    cfg.update(defaults)
    cfg["setup_complete"] = False
    cfgmod.save_config(cfg)
    from . import fabric as fabricmod
    fabricmod.seed_builtins(cfg, store)
    store.log("system", "factory reset — awaiting first-run setup")


# ---------------------------------------------------------------------------
# Terminal wizard (agentos setup / first launch of the TUI)
# ---------------------------------------------------------------------------

def _ask(prompt: str, default: str = "") -> str:
    tag = f" [{default}]" if default else ""
    val = input(f"  {prompt}{tag}: ").strip()
    return val or default


def _offer_local_runtime() -> bool:
    """Offer to install a local model runtime during first-run setup.

    Returns True if something was installed. Nothing happens without a yes, and
    the exact command is printed first — the same contract components.py keeps
    everywhere else.
    """
    from . import components

    entry = next((c for c in components.catalog() if c["id"] == "ollama"), None)
    if not entry or entry["installed"]:
        return False
    print("\n  No local model runtime found on this machine.")
    print("  Without one, AgentOS needs a cloud API key to think at all.")
    print(f"  {entry['title']} — {entry['unlocks']}")
    if not entry["available"]:
        print(f"  Cannot install it here: {entry['reason']}")
        return False
    print(f"  It would run:  {entry['command']}")
    if not _ask("  Install it now? (y/n)", "y").lower().startswith("y"):
        print("  (skipped — you can add it later in Settings → Components)")
        return False
    print("  installing… (this downloads a few hundred MB)")
    res = asyncio.run(components.install("ollama"))
    ok = bool(res.get("ok"))
    print(f"  {'✓' if ok else '×'} {res.get('message', '')}")
    if res.get("needs_terminal") and res.get("command"):
        print(f"  Run this yourself, then re-run setup:  {res['command']}")
    if ok:
        print("  Pull a model when you are ready:  ollama pull llama3.2")
    return bool(ok)


def run_cli_wizard() -> None:
    from . import localeinfo
    from . import providers
    cfg = cfgmod.load_config()
    print("\n▲ AgentOS first-time setup — five quick questions.\n")

    name = _ask("1/5  Name your agent", cfg.get("agent_name") or "Bento")

    local = asyncio.run(providers.ollama_models(cfg["providers"]["ollama"]["base_url"]))
    model, prov_choices = "", {}

    # No local runtime at all used to fall straight through to "give me a cloud API
    # key", which is a poor first run for someone installing a private, self-hosted
    # OS — and it never said that running models locally was even an option.
    if not local:
        offer = _offer_local_runtime()
        if offer:
            local = asyncio.run(providers.ollama_models(
                cfg["providers"]["ollama"]["base_url"]))
    if local:
        print("\n  2/5  Pick your agent's brain (local Ollama models found):")
        for i, m in enumerate(local, 1):
            print(f"       {i}. ollama/{m}")
        print("       c. use a cloud model instead (API key)")
        pick = _ask("Choice", "1")
        if pick.lower() != "c" and pick.isdigit() and 1 <= int(pick) <= len(local):
            model = f"ollama/{local[int(pick) - 1]}"
    if not model:
        # Same catalogue as the desktop's step, in the same order — a headless Pi
        # over SSH must not offer a smaller menu than the browser does.
        print("\n  2/5  An AI service to think with — which one? The free ones need no card.")
        for i, g in enumerate(_bs.GUIDE, 1):
            print(f"       {i}. {_bs.label(g)}{'  · free, no card' if g['free'] else ''}")
        pick = _ask("Service", "1")
        idx = int(pick) - 1 if pick.isdigit() and 1 <= int(pick) <= len(CLOUD_PROVIDERS) else 0
        g = _bs.GUIDE[idx]
        # the same steps, check and refusals as the browser's brain step (brainsetup.py)
        print(f"\n       Get a key: {g['key_url']}")
        for n, step in enumerate(g["steps"], 1):
            print(f"         {n}. {step}")
        print(f"       {g.get('allowance') or g['cost']}\n       {_bs.NOT_A_SUBSCRIPTION}")
        for _try in range(3):
            key = _bs.clean_key(_ask("Paste the key (Enter to skip)"))
            if not key:
                print("  (no key: add one later in Settings → AI providers)")
                break
            got = asyncio.run(_bs.check_key(g["id"], key, cfg, free=bool(g["free"])))
            if got.get("ok"):
                prov = got["provider"]
                prov_choices[prov] = {"api_key": key}
                model = f"{prov}/{got['model']}"
                if got.get("moved"):
                    print(f"  {got['moved']}")
                print(f"  ✓ The key works. It will think with {got['model']}.")
                break
            print(f"  ✗ {got.get('error')}")

    print("\n  3/5  Autonomy — how much can the agent do without asking?")
    print("       1. paranoid (ask for all but reading)  2. balanced (ask for risky)  3. full (never ask)")
    autonomy = {"1": "paranoid", "2": "balanced", "3": "full"}.get(_ask("Choice", "2"), "balanced")

    auto = _ask("4/5  Start AgentOS automatically at boot/login? (y/n)", "y").lower().startswith("y")

    # voice parity with the UI wizard; the wallpaper question is desktop-only and skipped here
    voice = _ask("5/5  Speak replies aloud in the desktop UI? (y/n)", "n").lower().startswith("y")

    report = apply_setup(cfg, {"agent_name": name, "autonomy": autonomy, "default_model": model,
                               "providers": prov_choices, "autostart": auto,
                               "open_at_login": auto, "voice": voice})
    print("\n✓ Setup complete:")
    for line in report["applied"]:
        print(f"    · {line}")
    if report["autostart"]:
        print(f"    · autostart: {report['autostart']}")
    if report["boot"]:
        print(f"    · boot: {report['boot']}")
    print("\n  Run `agentos` for the desktop UI, `agentos tui` for this terminal UI,")
    print("  or `agentos ask \"...\"` for one-shot tasks. Docs: 📖 Docs app / tab 8 in the TUI.\n")
