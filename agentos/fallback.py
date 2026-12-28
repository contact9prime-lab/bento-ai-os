"""If the lead's brain isn't available, the next one answers.

Asked for from Settings → AI providers, with Claude Code as the brain: "we can also give a pool
of models it can take from based on availability; if one is not available, point to the other".
`brain_fallbacks` (a USER_KEY, beside `default_model`) is an ordered list of brains, each the
same {executor, model} pair the brain picker writes. A chat turn that produced no answer and
failed because its brain was unavailable is asked again of the next one, once each, in order,
and the chat says so. Three rules:

  * Only UNAVAILABLE is a reason. A usage limit, a sign-in that lapsed, an overloaded or
    unreachable service, a CLI that isn't installed: the next brain may well answer. A turn the
    person stopped, or one the gate refused, is never retried on another brain; that would be
    a way around the stop or the refusal.
  * A brain this machine can't run right now is skipped, never tried (`usable`).
  * The list is validated at the write (`clean`), like the picker: an engine this machine
    doesn't know, or a provider model with no provider, is refused in a sentence.

Free of HTTP and asyncio: the chat runner, the route and `bento brain fallbacks` call it.
"""
from __future__ import annotations

import re

MAX = 4                     # brains after the first: each is a turn the person waits through

# what an unavailable brain says, across Claude Code, Gemini CLI, Codex and the providers
_UNAVAILABLE = re.compile(
    r"usage limit|rate.?limit|limit (?:reached|exceeded)|hit your limit|quota|credit|billing|"
    r"overloaded|capacity|too many requests|\b429\b|\b529\b|\b503\b|\b502\b|service unavailable|"
    r"not logged in|log ?in|sign ?in|unauthori[sz]ed|\b401\b|authenticat|api key|invalid.{0,20}key|"
    r"connect(?:ion)? (?:error|refused|failed)|could not connect|all connection attempts failed|"
    r"timed? ?out|unreachable|not installed|no such file|command not found|not available|"
    r"model .{0,40}not found|does not exist|no brain|no model|"
    # the jail could not start the CLI at all (bwrap's own refusal), so it never answered
    r"^bwrap: |\bbwrap: can't|read-only file system", re.I | re.M)
# never a reason to try another brain
_NOT_A_REASON = re.compile(r"turn stopped|cancel|denied|not allowed|refused by|blocked by", re.I)


def unavailable(errors: list[str]) -> bool:
    """Did these errors say the brain could not answer at all (rather than refused)?"""
    text = " ".join(str(e or "") for e in errors)
    return bool(text.strip()) and not _NOT_A_REASON.search(text) and bool(_UNAVAILABLE.search(text))


_AT_LIMIT = re.compile(r"usage limit|limit (?:reached|exceeded)|hit your limit|quota|out of credit|credit balance", re.I)


def at_limit(why: str) -> bool:
    """Whether what a brain said is that its plan's own allowance is used up."""
    return bool(_AT_LIMIT.search(str(why or "")))


def key(executor: str, model: str = "") -> str:
    """What a brain is called in `_tried`: the model for a provider, the CLI otherwise."""
    return model if (executor or "aria") == "aria" else executor


def clean(items, cfg: dict | None = None) -> list[dict]:
    """The stored shape, refused in a sentence when a brain isn't one this machine knows."""
    from . import executors as execmod
    out, seen = [], set()
    for it in list(items or [])[:MAX]:
        if not isinstance(it, dict):
            raise ValueError("each fallback is an executor and a model")
        ex = str(it.get("executor") or "aria").strip()
        model = str(it.get("model") or "").strip()[:160]
        if ex not in execmod.ENGINES and ex not in (cfg or {}).get("providers", {}):
            raise ValueError(f"'{ex}' is not a brain this machine knows")
        if ex in (cfg or {}).get("providers", {}):     # a provider named as the executor
            model = model if "/" in model else f"{ex}/{model}" if model else ""
            ex = "aria"
        if ex == "aria" and "/" not in model:
            raise ValueError("choose one of the provider's models for a fallback")
        k = key(ex, model)
        if k in seen:
            continue
        seen.add(k)
        out.append({"executor": ex, "model": model})
    return out


def chain(cfg: dict) -> list[dict]:
    """The brains a turn falls back to, in order: the lead's other self first (twin.py), when
    the person let it take over, then the saved list."""
    try:
        out = clean((cfg or {}).get("brain_fallbacks") or [], cfg)
    except ValueError:
        out = []
    from . import twin as twinmod
    tb = twinmod.brain(cfg or {})
    if tb and not any(f["executor"] == tb["executor"] and f["model"] == tb["model"] for f in out):
        out = [tb] + out
    return out


def usable(cfg: dict, fb: dict) -> bool:
    """Can this machine run that brain right now? A CLI must be installed and switched on; a provider must be
    switched on and, for a cloud one, have its key."""
    from . import executors as execmod
    ex, model = fb.get("executor") or "aria", fb.get("model") or ""
    if ex != "aria":
        return (execmod.drives(ex) and not execmod.switched_off(cfg, ex)
                and bool(execmod.probe(ex).get("installed")))
    prov = model.split("/", 1)[0]
    p = ((cfg or {}).get("providers") or {}).get(prov)
    if p is None:
        return False
    if p.get("enabled") is False:
        return False
    return prov in ("ollama", "custom", "pool") or bool(p.get("api_key"))


def next_for(cfg: dict, tried: list[str]) -> dict | None:
    """The first fallback not yet tried this turn that can run here."""
    for fb in chain(cfg):
        if key(fb["executor"], fb["model"]) in tried:
            continue
        if usable(cfg, fb):
            return fb
    return None


def after(cfg: dict, tried: list, engine: str, model: str, errors: list, said: str,
          skip: list | None = None) -> dict | None:
    """The brain to ask next, for a turn that just ended; None when this one answered, or
    stopped for a reason that is not the brain's (a stop, a refusal), or nothing is left.

    One reading for every surface that runs the lead's turn: the desktop's chat, Telegram,
    WhatsApp and a schedule. It lived in the chat runner alone, so a usage limit or a lapsed
    sign-in simply failed everywhere nobody was watching. Adds the brain that failed to
    `tried`; `skip` names brains this caller may not use at all."""
    said = (said or "").strip()
    if said and not said.startswith("[error]"):
        return None
    if not unavailable(list(errors or []) + [said]):
        return None
    tried.append(key(engine or "aria", "" if (engine or "aria") != "aria" else model))
    return next_for(cfg, tried + list(skip or []))


def request(fb: dict) -> str:
    """What the chat runner is handed as the turn's model: a CLI by its id, a provider's model
    by its full id (resolve_engine reads both)."""
    return fb["executor"] if fb["executor"] != "aria" else fb["model"]


def words(fb: dict) -> str:
    from . import executors as execmod
    if fb["executor"] == "aria":
        return fb["model"]
    title = execmod.EXECUTORS_BY_ID.get(fb["executor"], {}).get("title", fb["executor"])
    return title + (f" ({fb['model']})" if fb.get("model") else "")


# ---- work nobody is watching ---------------------------------------------------------------------
# A chat asks the next brain by itself (`after`). A mission's thinking, its steps and its people read the machine's
# brain directly, so one usage limit stopped them all until it reset. Asked for as "Bento should be a layer on top of
# it": the work is Bento's, and whichever AI app can think right now does the thinking.

OUT: dict = {}                       # (account, brain) -> until when it is left alone
OUT_S, OUT_MAX_S = 20 * 60, 8 * 3600
TELL: list = [None]                  # the server's: said once each time somebody else carries on
_RESETS = re.compile(r"(?:resets?|again|until)\s+(?:at\s+)?(\d{1,2})(?::(\d\d))?\s*([ap]\.?m)?", re.I)


def back_at(text: str, now: float) -> float:
    """When it says it is back ("resets 3pm"), else in twenty minutes. Never further than one limit's length."""
    import datetime as dt
    m = _RESETS.search(text or "")
    if m and (m[2] or m[3]) and int(m[1]) < 24 and int(m[2] or 0) < 60:
        h = int(m[1]) % 12 + (12 if (m[3] or "").lower().startswith("p") else 0) if m[3] else int(m[1])
        t = dt.datetime.fromtimestamp(now).replace(hour=h, minute=int(m[2] or 0), second=0, microsecond=0)
        t = t if t.timestamp() > now else t + dt.timedelta(days=1)
        if t.timestamp() - now <= OUT_MAX_S:
            return t.timestamp()
    return now + OUT_S


def _main(cfg: dict) -> tuple[str, str]:
    from . import executors as execmod
    eng = execmod.resolve_engine(cfg)
    return eng, "" if eng != "aria" else str((cfg or {}).get("default_model") or "")


def _out(now: float) -> list[str]:
    from . import users
    uid = users.current() or ""
    return [k for (u, k), t in OUT.items() if u == uid and t > now]


def failed(cfg: dict, engine: str, model: str, errors: list, now: float | None = None) -> bool:
    """This brain couldn't answer at all. True when another one here carries on instead."""
    import time

    from . import users
    if not unavailable(errors):
        return False
    now, k = time.time() if now is None else now, key(engine or "aria", "" if (engine or "aria") != "aria" else model)
    nxt = next_for(cfg, [*_out(now), k])
    if not nxt:
        return False
    until = back_at(" ".join(str(e) for e in errors), now)
    fresh = OUT.get((users.current() or "", k), 0) <= now
    OUT[(users.current() or "", k)] = until
    if fresh and TELL[0]:
        TELL[0](words({"executor": engine or "aria", "model": model if (engine or "aria") == "aria" else ""}), words(nxt), until)
    return True


def cover(cfg: dict, now: float | None = None) -> dict:
    """The settings work runs with right now: the person's own, or the next brain's while theirs is out."""
    import time
    now = time.time() if now is None else now
    out = _out(now) if OUT else []
    if not out or key(*_main(cfg)) not in out:
        return cfg
    nxt = next_for(cfg, out)
    if not nxt:
        return cfg
    return {**dict(cfg), "engine": nxt["executor"], **({"default_model": nxt["model"]} if nxt["executor"] == "aria" else {})}


def offer(cfg: dict) -> dict | None:
    """Another AI app that is here, switched on, and not yet asked to carry on: what to offer. None when there's no gap."""
    from . import executors as execmod
    main, _m = _main(cfg)
    if chain(cfg) or main == "aria":
        return None
    for e in execmod.EXECUTORS_BY_ID:
        if e != main and execmod.drives(e) and usable(cfg, {"executor": e, "model": ""}):
            return {"executor": e, "model": "", "words": words({"executor": e, "model": ""}), "main": words({"executor": main, "model": ""})}
    return None
