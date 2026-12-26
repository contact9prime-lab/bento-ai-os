"""Reminders, and whether anything of the person's can buzz.

"Remind me every weekday at 7:30 to log my miles" used to make a scheduled AI job whose answer waited in
Bento. Asked if the phone would buzz, the agent said "don't count on it yet", after the fact. Two things here:

- a schedule may be a REMINDER (`tasks.remind`): the words, to the person, sent as they are. No AI runs, so it
  costs nothing and can't be late because a model is busy. It goes to the phones with Bento's notifications on,
  else to their Telegram, else their WhatsApp, and shows on every open page.
- `reach` says which of those there is, so whoever sets one up is told at that moment, with the way to fix it.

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


def reach(cfg: dict) -> str:
    """'push', 'telegram', 'whatsapp' or '': where a reminder of this account's goes first."""
    from . import users, webpush
    with contextlib.suppress(Exception):
        if webpush.has_devices(users.home_for(users.current()), "reminder"):
            return "push"
    t, w = cfg.get("telegram") or {}, cfg.get("whatsapp") or {}
    if t.get("enabled") and t.get("owner_chat_id"):
        return "telegram"
    if w.get("enabled") and w.get("owner_wa_id"):
        return "whatsapp"
    return ""


def reach_words(cfg: dict) -> str:
    """For whoever just set one up."""
    how = reach(cfg)
    return {"push": "It buzzes their phone: notifications are on.", "telegram": "It arrives on their Telegram.",
            "whatsapp": "It arrives on their WhatsApp."}.get(how, FIX)


async def deliver(toolbox, cfg: dict, words: str) -> str:
    """Send one that is due. The push is the broadcast's (webpush.py hears the `reminder` event)."""
    how = reach(cfg)
    if how in ("telegram", "whatsapp"):
        got = str(await getattr(toolbox, how + "_send")("⏰ " + words))
        if got.startswith("[error]"):
            return f"{got} It showed inside Bento."
        return f"sent to {how.capitalize() if how == 'telegram' else 'WhatsApp'}"
    return "sent to the phones with notifications on" if how else "shown inside Bento; no phone is set up to buzz"
