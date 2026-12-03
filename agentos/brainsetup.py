"""Giving a new machine its brain, for somebody who has never set one up.

Asked for as "at the time of onboarding, for a new noob person who doesn't understand how to set
up an LLM, it's very difficult". The old step asked for a provider, an API key and a model id in
three boxes, offered Ollama by its name, and printed `curl … | sh` lines for agents that weren't
installed. Somebody new doesn't know what any of those are. This module is what the step is built
on now, and `bento setup` reads the same answers:

- **Three plain choices.** An AI service with a key (the fastest and smartest), a free one that
  runs on this computer, or an AI app already installed here. `local_plan` says from the machine's
  own memory and disk whether the second fits, and which model, before anything downloads.
- **Each service says where its key is, in steps** (`GUIDE`): the page to open, what to press, what
  it costs, and that a ChatGPT Plus or Claude Pro subscription is not a key.
- **Free, no card, is its own way** (`FREE`). Asked for as "the setup needs to be a lot easier for
  people who don't have an LLM: sign up in a cloud service which offers free tiers". Gemini, Groq and
  OpenRouter's free models give a daily allowance to anybody who signs in, no card. A free key starts
  on the model with the most room in that allowance (`free_model`, or for OpenRouter a free model
  read from its own list), and a second free key can be kept as a backup (`add_backup`): when one
  allowance runs out, `fallback.py` hands the turn to the next.
- **A key is checked before it is saved** (`check_key`), by listing the service's models, which
  spends nothing. A refusal is a sentence that says what to do. A key pasted under the wrong
  service is recognised by its start (`guess`) and moved, said in words. The model is the
  catalogue's (modelcatalog.py), never typed.

Kept free of HTTP routes and the event loop's state: the server and the CLI call the same three
functions. `AGENTOS_KEYCHECK_BASE` points every check at one host (the real paths kept), so the
whole step can be walked through against a stand-in, the `AGENTOS_SIGNIN_BASE` idea.
"""
from __future__ import annotations

import os
import shutil
from urllib.parse import urlsplit

from . import modelcatalog

NOT_A_SUBSCRIPTION = ("A ChatGPT Plus or Claude Pro subscription isn't an API key. The key comes "
                      "from the service's developer site and is paid for separately.")

# id, the name people know, who makes it, where the key is, the steps on that page, what it costs,
# how its keys start (only starts that belong to one service), and whether it is in the short list.
GUIDE: tuple[dict, ...] = (
    # Free tiers, checked 2026-12-03 (none of the three publishes a fixed table; read through
    # search): Gemini's free tier gives Flash-Lite the most requests a day (about 500, against
    # about 20 on Flash); Groq's free plan serves gpt-oss with no card; OpenRouter's `:free`
    # models take about 50 requests a day on an account that never bought credit.
    {"id": "google", "name": "Gemini", "maker": "Google", "site": "Google AI Studio",
     "key_url": "https://aistudio.google.com/apikey",
     "steps": ("Sign in with your Google account.", "Press Create API key.",
               "Copy the key and paste it below."),
     "cost": "Free to start: Google gives a daily allowance at no charge.", "free": True,
     "allowance": "Free, no card. Bento starts on Gemini Flash-Lite, which has the biggest free "
                  "allowance, a few hundred requests a day. Google sets it and can change it.",
     "free_model": "gemini-3.5-flash-lite",
     "prefix": ("AIza",), "short": True},
    {"id": "groq", "name": "Groq", "maker": "Groq", "site": "GroqCloud",
     "key_url": "https://console.groq.com/keys",
     "steps": ("Sign in with Google, GitHub or an email address.", "Press Create API Key.",
               "Copy the key and paste it below."),
     "cost": "Free plan with a daily allowance, no card. Paid plans lift the limits.", "free": True,
     "allowance": "Free, no card, and very fast. Groq gives a daily allowance on its free plan "
                  "and can change it.",
     "prefix": ("gsk_",), "short": False},
    {"id": "anthropic", "name": "Claude", "maker": "Anthropic", "site": "the Claude Console",
     "key_url": "https://console.anthropic.com/settings/keys",
     "steps": ("Sign in, or make an account.", "Add a little credit under Billing.",
               "Press Create Key, then copy it and paste it below."),
     "cost": "You pay for what you use, from credit you add.", "free": False,
     "prefix": ("sk-ant-",), "short": True},
    {"id": "openai", "name": "GPT", "maker": "OpenAI", "site": "the OpenAI platform",
     "key_url": "https://platform.openai.com/api-keys",
     "steps": ("Sign in, or make an account.", "Add a little credit under Billing.",
               "Press Create new secret key, then copy it and paste it below."),
     "cost": "You pay for what you use, from credit you add.", "free": False,
     "prefix": ("sk-proj-", "sk-svcacct-"), "short": True},
    {"id": "openrouter", "name": "OpenRouter", "maker": "many AI makers, one key", "site": "OpenRouter",
     "key_url": "https://openrouter.ai/keys",
     "steps": ("Sign in, or make an account.",
               "Press Create Key. The free models need no credit.",
               "Copy the key and paste it below."),
     "cost": "Its free models cost nothing. The others are paid from credit you add.", "free": True,
     "allowance": "Free, no card, on OpenRouter's free models: about 50 requests a day across "
                  "them. Adding $10 of credit once raises that to about 1,000.",
     "prefix": ("sk-or-",), "short": True},
    {"id": "deepseek", "name": "DeepSeek", "maker": "DeepSeek", "site": "the DeepSeek platform",
     "key_url": "https://platform.deepseek.com/api_keys",
     "steps": ("Sign in, or make an account.", "Top up a little credit.",
               "Press Create new API key, then copy it and paste it below."),
     "cost": "You pay for what you use, from credit you add.", "free": False,
     "prefix": (), "short": False},
    {"id": "moonshot", "name": "Kimi", "maker": "Moonshot", "site": "the Moonshot platform",
     "key_url": "https://platform.moonshot.ai/console/api-keys",
     "steps": ("Sign in, or make an account.", "Top up a little credit.",
               "Press Create API Key, then copy it and paste it below."),
     "cost": "You pay for what you use, from credit you add.", "free": False,
     "prefix": (), "short": False},
)

# A model that runs on this computer, by how much memory it has. Tags and sizes from Ollama's own
# library page for qwen3.5 (the default quantised builds), checked 2026-12-01. The owner's machine
# runs qwen3.5:9b. Below MIN_RAM_GB it is not offered as the way to start.
LOCAL = ((14, "qwen3.5:9b", 6.6, "the strongest of the three"),
         (7, "qwen3.5:4b", 3.4, "a good balance for this computer"),
         (4, "qwen3.5:2b", 2.7, "small, for a computer with little memory"))
MIN_RAM_GB = 4


#: The services that give a key with a free daily allowance and ask for no card, in the order the
#: free way offers them.
FREE = tuple(g["id"] for g in GUIDE if g.get("free"))


def label(g: dict) -> str:
    """'Gemini (Google)', or just the name when the maker has the same one (DeepSeek)."""
    return g["name"] if g["maker"] == g["name"] else f"{g['name']} ({g['maker']})"


def entry(pid: str) -> dict | None:
    return next((g for g in GUIDE if g["id"] == pid), None)


def guide() -> list[dict]:
    """The services as the page draws them, each with the model it will start on."""
    return [{**{k: (list(v) if isinstance(v, tuple) else v) for k, v in g.items()},
             "model": modelcatalog.default(g["id"]), "models": modelcatalog.suggested(g["id"])}
            for g in GUIDE]


def free_guide() -> list[dict]:
    """Only the services with a free allowance and no card, for the free way."""
    return [g for g in guide() if g["id"] in FREE]


def clean_key(key) -> str:
    """What somebody pasted, as a key: spaces, quotes and a leading `Bearer` taken off."""
    k = str(key or "").strip().strip("\"'`").strip()
    if k.lower().startswith("bearer "):
        k = k[7:].strip()
    return k


def guess(key: str) -> str:
    """The service a key belongs to, from how it starts; '' when its start is shared or unknown."""
    k = clean_key(key)
    for g in GUIDE:
        if any(k.startswith(p) for p in g["prefix"]):
            return g["id"]
    return ""


def _shape_problem(pid: str, key: str) -> str:
    g = entry(pid) or {}
    if not key:
        return "Paste the key first."
    if any(c.isspace() for c in key):
        return "That has spaces in it, so it isn't one key. Copy just the key and paste it again."
    if len(key) < 20:
        return f"That's too short to be a key. On {g.get('site', 'the site')}, copy the whole key."
    if key.startswith("http"):
        return "That's a web address. Open it, make a key there, and paste the key itself."
    return ""


def _base(pid: str, cfg: dict) -> str:
    over = os.environ.get("AGENTOS_KEYCHECK_BASE", "").rstrip("/")
    conf = ((cfg or {}).get("providers") or {}).get(pid) or {}
    real = str(conf.get("base_url") or "").rstrip("/")
    if not over:
        return real
    path = urlsplit(real).path if real else ""
    return over + path


def _request(pid: str, key: str, cfg: dict) -> tuple[str, dict]:
    """The one GET that proves a key: a model listing, which spends nothing."""
    from . import providers
    base = _base(pid, cfg)
    if pid == "anthropic":
        return base + "/v1/models", {"x-api-key": key, "anthropic-version": "2023-06-01"}
    if pid == "google":
        return base + "/v1beta/models", {"x-goog-api-key": key}
    if pid == "openrouter":                 # its model list needs no key, so ask about the key
        return base + "/key", {"Authorization": f"Bearer {key}"}
    root = providers.openai_base(pid, {"base_url": base})
    return root + "/models", {"Authorization": f"Bearer {key}"}


def _models_in(pid: str, body) -> list[str]:
    rows = []
    if isinstance(body, dict):
        rows = body.get("data") if isinstance(body.get("data"), list) else body.get("models") or []
    out = []
    for r in rows if isinstance(rows, list) else []:
        mid = r.get("id") or r.get("name") if isinstance(r, dict) else r
        if isinstance(mid, str) and mid.strip():
            out.append(mid.strip().removeprefix("models/"))
    return out


def pick_model(pid: str, listed: list[str], free: bool = False) -> str:
    """The catalogue's default, or the first catalogue model the key can reach. On the free way,
    the service's `free_model` when it has one and the key can reach it."""
    fm = (entry(pid) or {}).get("free_model", "") if free else ""
    if fm and (not listed or fm in listed):
        return fm
    want = modelcatalog.default(pid)
    if not listed or want in listed:
        return want
    return next((m for m in modelcatalog.suggested(pid) if m in listed), want)


def free_openrouter(rows) -> str:
    """A free OpenRouter model that can use tools, read from its own model list, never typed.

    An agent calls tools on nearly every turn, so a free model that can't is no brain at all. Of
    those, the one with the longest context, then by name, so the answer is the same each time."""
    good = []
    for r in rows if isinstance(rows, list) else []:
        if not isinstance(r, dict) or not isinstance(r.get("id"), str):
            continue
        price = r.get("pricing") or {}
        free = r["id"].endswith(":free") or (str(price.get("prompt")) in ("0", "0.0")
                                             and str(price.get("completion")) in ("0", "0.0"))
        if free and "tools" in (r.get("supported_parameters") or []):
            good.append((-int(r.get("context_length") or 0), r["id"]))
    return sorted(good)[0][1] if good else ""


def add_backup(cfg: dict, pid: str, model: str) -> list[dict]:
    """`brain_fallbacks` with this provider's model added at the end, once. A second free key is
    worth having because each allowance runs out on its own day; fallback.py moves the turn on."""
    from . import fallback
    have = fallback.chain(cfg)
    want = {"executor": "aria", "model": f"{pid}/{model}"}
    if want["model"] == (cfg.get("default_model") or "") or want in have:
        return have
    return fallback.clean(have + [want], cfg)


def _refusal(pid: str, status: int, text: str) -> str:
    g = entry(pid) or {}
    site, maker = g.get("site", "the site"), g.get("maker", "the service")
    low = (text or "").lower()
    starts = " or ".join(g.get("prefix") or ())
    again = f"Copy it again from {site}" + (f": it starts with {starts}." if starts else ".")
    if status in (401, 403) or "api key not valid" in low or "invalid api key" in low or "invalid x-api-key" in low:
        return f"That key wasn't accepted. {again}"
    if status == 402 or "credit" in low or "billing" in low or "insufficient" in low:
        return f"The key is right, but the account has no credit yet. Add some on {site}, then check again."
    if status == 429:
        return f"{maker} says it's busy right now. Wait a minute and check again."
    if status == 404:
        return f"{maker} didn't answer where Bento looked. Check the address in Settings → AI providers."
    return f"{maker} answered with an error ({status}). Try again in a moment."


async def check_key(pid: str, key: str, cfg: dict | None = None, timeout: float = 12.0,
                    free: bool = False) -> dict:
    """Does this key work? {ok, provider, model, models, moved?, allowance?} or {ok: False, error}.

    `pid` may be '' (then the key's start decides), and a key whose start belongs to another
    service moves there with `moved` saying so, because pasting a Claude key under Gemini is the
    commonest mistake a beginner makes here. `free` is the free way: the model with the most room
    in the free allowance, and `allowance` says what that allowance is."""
    import httpx
    key = clean_key(key)
    moved = ""
    if (g := guess(key)) and g != pid:
        moved = (f"That's a {entry(g)['name']} key, so it's set up as {entry(g)['name']}."
                 if pid else "")
        pid = g
    if not entry(pid):
        return {"ok": False, "error": "Choose which service the key is from."}
    if (bad := _shape_problem(pid, key)):
        return {"ok": False, "provider": pid, "error": bad}
    url, headers = _request(pid, key, cfg or {})
    try:
        async with httpx.AsyncClient(timeout=timeout) as c:
            r = await c.get(url, headers={**headers, "User-Agent": "bento-setup"})
    except (httpx.HTTPError, OSError):
        return {"ok": False, "provider": pid,
                "error": f"Couldn't reach {entry(pid)['maker']} from this computer. Check the internet "
                         "connection and try again."}
    if r.status_code != 200:
        return {"ok": False, "provider": pid, "error": _refusal(pid, r.status_code, r.text[:500])}
    try:
        body = r.json()
    except ValueError:
        body = {}
    listed = _models_in(pid, body)
    extra = {"moved": moved} if moved else {}
    if pid == "openrouter":
        # an account that never bought credit can only use the free models; so can the free way
        tier = bool(((body or {}).get("data") or {}).get("is_free_tier")) if isinstance(body, dict) else False
        if free or tier:
            try:
                async with httpx.AsyncClient(timeout=timeout) as c:
                    rows = (await c.get(_base(pid, cfg or {}) + "/models",
                                        headers={"User-Agent": "bento-setup"})).json().get("data")
            except (httpx.HTTPError, OSError, ValueError, AttributeError):
                rows = []
            fm = free_openrouter(rows)
            if not fm:
                return {"ok": False, "provider": pid,
                        "error": "The key works, but OpenRouter lists no free model that can use tools "
                                 "right now. Try Gemini or Groq, or add a little credit on OpenRouter."}
            return {"ok": True, "provider": pid, "model": fm, "models": [fm], "free": True,
                    "allowance": entry(pid)["allowance"], **extra}
    model = pick_model(pid, listed, free)
    choices = [m for m in modelcatalog.suggested(pid) if not listed or m in listed] or [model]
    if model not in choices:
        choices = [model] + choices
    if free and entry(pid).get("allowance"):
        extra.update(free=True, allowance=entry(pid)["allowance"])
    return {"ok": True, "provider": pid, "model": model, "models": choices, **extra}


def ram_gb() -> float:
    from . import profile
    return round((profile.machine().get("ram_mb") or 0) / 1024, 1)


def disk_free_gb(path: str) -> float:
    try:
        return round(shutil.disk_usage(path).free / 1e9, 1)
    except OSError:
        return 0.0


def local_plan(ram: float | None = None, free: float | None = None, home: str = "") -> dict:
    """Whether a model on this computer is a good way to start, which one, and why, in words."""
    ram = ram_gb() if ram is None else ram
    free = disk_free_gb(home or os.path.expanduser("~")) if free is None else free
    pick = next(((m, size, why) for floor, m, size, why in LOCAL if ram >= floor), None)
    if not pick:
        return {"fits": False, "ram_gb": ram, "model": "", "size_gb": 0,
                "why": f"This computer has {ram:g} GB of memory, which is too little to run an AI well. "
                       "A service with a key works better here."}
    model, size, why = pick
    if free and free < size + 2:
        return {"fits": False, "ram_gb": ram, "model": model, "size_gb": size,
                "why": f"It needs about {size + 2:g} GB of free space and this computer has {free:g} GB."}
    return {"fits": True, "ram_gb": ram, "model": model, "size_gb": size,
            "why": f"This computer has {ram:g} GB of memory, so Bento picks {model}: {why}. "
                   f"It downloads about {size:g} GB once."}


def ollama_installed() -> bool:
    return bool(shutil.which("ollama"))
