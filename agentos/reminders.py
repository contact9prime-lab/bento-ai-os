"""Reminders, and whether anything of the person's can buzz.

"Remind me every weekday at 7:30 to log my miles" used to make a scheduled AI job whose answer waited in
Bento. Asked if the phone would buzz, the agent said "don't count on it yet", after the fact. Two things here:

- a schedule may be a REMINDER (`tasks.remind`): the words, to the person, sent as they are. No AI runs, so it
  costs nothing and can't be late because a model is busy. It goes to the phones with Bento's notifications on,
  to their Telegram and to their WhatsApp (each unless they switched reminders off there), and shows on every open page.
- `places` says which of those there is, so whoever sets one up is told at that moment, with the way to fix it.

The words on a lock screen are the person's own ask, which is the one exception to webpush's rule that a notice
carries no title: a reminder that doesn't say what it is about is no reminder. They are cleaned and cut here."""
from __future__ import annotations

import contextlib

WORDS_MAX = 160
FIX = ("Nothing of theirs can buzz yet, so it only shows inside Bento. Say that plainly in your answer, and how to fix it: "
       "on the phone, put Bento on the Home Screen, open it from there and turn on notifications in More; or connect Telegram in Settings, Channels.")


def clean(words) -> str:
    from . import teamlink
    s = " ".join(teamlink.plain(str(words or "")).split())
    return s if len(s) <= WORDS_MAX else s[:WORDS_MAX].rsplit(" ", 1)[0] + "…"


def places(cfg: dict) -> list[str]:
    """Where a reminder of this account's goes: 'push', and each connected phone channel they left it on for."""
    from . import goalnews, users, webpush
    out, c = [], goalnews.conf(cfg)
    with contextlib.suppress(Exception):
        if webpush.has_devices(users.home_for(users.current()), "reminder"):
            out.append("push")
    t, w = cfg.get("telegram") or {}, cfg.get("whatsapp") or {}
    if t.get("enabled") and t.get("owner_chat_id") and goalnews.wants(c, "reminder", "telegram"):
        out.append("telegram")
    if w.get("enabled") and w.get("owner_wa_id") and goalnews.wants(c, "reminder", "whatsapp"):
        out.append("whatsapp")
    return out


NAMES = {"push": "the phones with notifications on", "telegram": "Telegram", "whatsapp": "WhatsApp"}


def reach_words(cfg: dict) -> str:
    """For whoever just set one up."""
    to = places(cfg)
    phones = [NAMES[p] for p in to if p != "push"]
    said = (["It buzzes their phone: notifications are on."] if "push" in to else []) + (["It arrives on their " + " and ".join(phones) + "."] if phones else [])
    return " ".join(said) or FIX


async def deliver(toolbox, cfg: dict, words: str) -> str:
    """Send one that is due, everywhere it goes. The push is the broadcast's (webpush.py hears the `reminder` event)."""
    went, bad = [], []
    for how in places(cfg):
        got = "" if how == "push" else str(await getattr(toolbox, how + "_send")("⏰ " + words))
        (bad if got.startswith("[error]") else went).append(got if got.startswith("[error]") else NAMES[how])
    if went:
        return "sent to " + ", ".join(went) + ("" if not bad else f" ({bad[0]})")
    return f"{bad[0]} It showed inside Bento." if bad else "shown inside Bento; no phone is set up to buzz"
