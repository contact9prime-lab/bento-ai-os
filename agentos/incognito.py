"""An incognito chat: it answers on the question alone, and keeps nothing it learns.

Asked for as "it needs some sort of an incognito mode to ignore these personalizations, so it can be like very rational about it". Once a chat knew
the person again (turncontext.py), every answer leaned towards what they had said before. Sometimes that is the last thing wanted: a second look at a
plan, a number they hope is right, a decision they have already half made.

What is left out: the soul, memory, facts, skills they kept, their ways, goals and missions, the company with its principles, and the team. What
is not learned: nothing from the chat goes into memory, the graph, the gaps or the suggestions, and other chats can't look it up. What stays: the web,
the Stage, making files, and the gate, which decides every step as in any chat. The chat itself is in the list like any other until it is deleted, and
the page says so.

Chosen before the first message (`choose`): a chat that has begun has already been answered by somebody who knew them. The person's switch, on the
page, on a phone (/incognito) and in the terminal; no tool sets it. No HTTP, no asyncio."""
from __future__ import annotations

WORDS = "Incognito: it ignores what it knows about you, and learns nothing from this chat."
LATE = "This chat has begun already. Start a new incognito one instead."

NOTE = """THIS CHAT IS INCOGNITO. The person switched off everything personal for it. You are told nothing about them, their work, their company or what they like, and
nothing said here is remembered afterwards, so never say you have noted or saved something about them.
Answer as a careful expert who has never met them. Reason from the question and from evidence you can check. Give the strongest case against as well as for, say how sure
you are and what would change your mind, and disagree when the facts do. Don't guess who they are, don't flatter, and don't soften a bad answer. When something about them
would change it, ask for that one thing."""

#: What reads or writes what Bento knows about somebody. Not offered in an incognito chat, and refused when called.
PERSONAL = frozenset(("remember", "recall", "forget", "kg_add", "kg_query", "past_chats", "remember_way", "save_skill", "use_skill", "update_soul", "usage_report", "about_me",
                      "goal_save", "goal_update", "goal_status", "work_on_goal", "mission_tell", "brief_item", "ask_app", "read_app_data", "community_recall", "delegate", "huddle",
                      "department_task", "add_to_company", "open_company", "new_company", "mail_search", "mail_read", "calendar_events"))
REFUSED = "This chat is incognito: nothing personal is read or kept here. Answer from the question itself, or ask the person for the one thing you need."


def on(store, cid: str) -> bool:
    if store is None or not cid:
        return False
    try:
        return bool((store.get_conversation(cid) or {}).get("incognito"))
    except Exception:                                                     # noqa: BLE001  a chat that can't be read is an ordinary one
        return False


def choose(store, cid: str, want: bool) -> str:
    """'' when it is set, or why it can't be."""
    c = store.get_conversation(cid)
    if not c:
        return "no such conversation"
    if bool(c.get("incognito")) == bool(want):
        return ""
    if store.db.execute("SELECT 1 FROM messages WHERE conversation_id=? LIMIT 1", (cid,)).fetchone():
        return LATE
    mark(store, cid, want)
    return ""


def mark(store, cid: str, want: bool = True) -> None:
    store.db.execute("UPDATE conversations SET incognito=? WHERE id=?", (1 if want else 0, cid))
    store.db.commit()
