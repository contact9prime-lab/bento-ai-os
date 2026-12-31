"""Background knowledge engine.

After each chat turn, a small LLM pass mines the exchange for durable user facts,
session context, and knowledge-graph triples — so memory and the knowledge base
populate themselves instead of waiting for the agent to volunteer a `remember`/
`kg_add` call. The same pass applies corrections: facts the user contradicted are
updated or retracted rather than accumulating alongside stale versions.

A periodic maintenance loop keeps the knowledge healthy:
  - embeds memories for semantic recall (Ollama embed model, auto-detected),
  - rolls idle conversations' session memories up into durable user memories,
  - merges duplicate knowledge-graph entities ("Ada" / "ada lovelace").
"""

import asyncio
import contextlib
import json
import math
import re
import time

import httpx

from . import providers

EXTRACT_PROMPT = """You are the memory subsystem of Bento. Analyze one exchange between the user and the assistant and extract knowledge worth keeping. Be selective — most exchanges contain little or nothing worth storing. Never invent facts that are not in the text.

{space_header}
Return ONLY a JSON object (no markdown, no commentary) with this exact shape:
{{
  "user_memories": ["durable facts about the user or their machine that will still matter in future conversations NO MATTER what they are working on: name, role, preferences, tools, recurring goals"],
  "space_memories": ["facts about the CURRENT SPACE named above: its goals, its stack, the people in it, decisions taken inside it. True there, not necessarily anywhere else"],
  "session_memories": ["context that matters only within THIS ongoing conversation: what the user is currently trying to do, decisions made, constraints agreed, state of the task"],
  "facts": [{{"subject": "...", "relation": "...", "object": "...", "subject_type": "person|project|tool|org|place|concept|", "object_type": "...", "scope": "global|space"}}],
  "updates": [{{"old": "<one of the existing memories below that this exchange corrected>", "new": "<the corrected version>"}}],
  "retractions": ["<one of the existing memories below that this exchange showed to be wrong or withdrawn>"]
}}

Rules:
- Every list may be empty. Prefer empty over noise. Small talk, questions answered from general knowledge, and failed attempts usually yield NOTHING.
- Do not re-store anything already covered by the existing memories listed below.
- "updates"/"retractions" must quote an existing memory VERBATIM in "old"/the retraction — only when the user explicitly corrected or withdrew it.
- Each memory is one short self-contained sentence.
- Facts are (subject, relation, object) triples about named entities and how they connect, e.g. ("Ada", "works at", "Northwind"). Whenever the exchange names a person, an organisation, a project, a product, a tool or a place and says how it relates to something, add the fact, even when it is also a memory: the graph is how the user sees what you know. Use short relations ("works at", "uses", "lives in", "is building", "sells").
- GLOBAL vs SPACE, the one test that decides it: if the fact would STILL BE TRUE after this project ends, it is a user_memory and its triples are "global". If it stops being true when the project does, it is a space_memory and its triples are "space". "Ada works at Northwind" is global. "This project deploys on Fridays" is space.
- When there is no current space, put everything durable in "user_memories" and leave "space_memories" empty.

Existing user memories (do NOT duplicate):
{existing}

=== The exchange ===
User: {user_text}

Assistant: {assistant_text}
=== end exchange ==="""

ROLLUP_PROMPT = """You are the memory subsystem of Bento. A conversation has gone idle. Below are its session memories (working context captured while it was active). Distill anything of LASTING value into durable user memories; discard everything that only mattered inside that conversation.

Return ONLY a JSON object: {{"user_memories": ["..."]}} — 0 to 3 short self-contained sentences. Usually 0 or 1. Do not duplicate the existing user memories listed below.

Conversation title: {title}

Session memories:
{memories}

Existing user memories (do NOT duplicate):
{existing}"""

KG_DEDUP_PROMPT = """You maintain the knowledge graph of Bento. Below is the list of entity names currently in the graph. Identify groups that are clearly the SAME real-world entity (case variants, with/without surname, abbreviations, obvious typos). Be conservative: when in doubt, do not merge.

Return ONLY a JSON object: {{"merges": [{{"keep": "<best canonical name>", "merge": ["<duplicate name>", ...]}}]}} — empty list if nothing should merge.

Entities:
{names}"""


def _mem_cfg(cfg: dict) -> dict:
    return cfg.get("memory") or {}


# -- foreground-first scheduling ---------------------------------------------
# Local model servers (Ollama) serialize requests, so a background extraction or
# maintenance call issued mid-conversation makes the user's next turn queue behind
# it — chat feels stuck. Foreground turns register here; background LLM work waits
# until the machine is idle (or a generous timeout passes).

_active_turns = {"n": 0}
# When did the user last talk to us? Idle triggers and the "while you were away"
# briefing read this. `ts` is 0.0 until a turn happens in this process; `boot`
# keeps idle math sane on a fresh start (idle counts from server start, not 1970).
_last_turn = {"ts": 0.0, "boot": time.time()}


def turn_started():
    _active_turns["n"] += 1
    _last_turn["ts"] = time.time()


def turn_ended():
    _active_turns["n"] = max(0, _active_turns["n"] - 1)
    _last_turn["ts"] = time.time()


def active_turns() -> int:
    """How many turns are running right now, on any surface — the lead's BUSY in the
    playground roll call (agentos/playground.py)."""
    return _active_turns["n"]


def last_turn_ts() -> float:
    """Timestamp idle periods are measured from (last turn, else process start)."""
    return _last_turn["ts"] or _last_turn["boot"]


def last_turn_seen() -> float:
    """Last turn in THIS process; 0.0 if none yet (the briefing falls back to the DB)."""
    return _last_turn["ts"]


def _is_local(model_id: str) -> bool:
    return providers.parse_model_id(model_id or "")[0] == "ollama"


async def wait_model_idle(model_id: str = "", max_wait: float = 900):
    """Only local models contend for the GPU — cloud APIs handle requests in
    parallel, so background calls to them never need to wait."""
    if model_id and not _is_local(model_id):
        return
    waited = 0.0
    while _active_turns["n"] > 0 and waited < max_wait:
        await asyncio.sleep(3)
        waited += 3


def _parse_json(text: str) -> dict:
    """Extract the first JSON object from model output (tolerates code fences/prose)."""
    text = re.sub(r"^```(json)?|```$", "", text.strip(), flags=re.MULTILINE)
    start = text.find("{")
    if start < 0:
        return {}
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(text[start:i + 1])
                except Exception:
                    return {}
    return {}


# ---------------------------------------------------------------------------
# Embeddings & semantic recall
# ---------------------------------------------------------------------------

_embed_cache = {"model": None, "ts": 0.0}


async def embed_model(cfg: dict) -> str | None:
    """The embedding model to use: memory.embed_model, or the first embedding-ish
    model installed in Ollama. None disables semantic recall (keyword fallback)."""
    mc = _mem_cfg(cfg)
    if mc.get("embed_model"):
        return mc["embed_model"]
    if time.time() - _embed_cache["ts"] < 300:
        return _embed_cache["model"]
    names = await providers.ollama_models(cfg["providers"]["ollama"]["base_url"])
    hints = ("embed", "minilm", "bge-", "bge:", "arctic")
    pick = next((n for n in names if any(h in n.lower() for h in hints)), None)
    _embed_cache.update(model=pick, ts=time.time())
    return pick


async def embed_texts(cfg: dict, texts: list[str]) -> list[list[float]] | None:
    """Embed texts via Ollama. Returns None when no embed model is available."""
    if not texts:
        return []
    model = await embed_model(cfg)
    if not model:
        return None
    base = cfg["providers"]["ollama"]["base_url"]
    async with httpx.AsyncClient(timeout=120.0) as client:
        r = await client.post(f"{base}/api/embed",
                              json={"model": model, "input": texts, "truncate": True})
        r.raise_for_status()
        return r.json().get("embeddings") or None


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(x * x for x in b))
    return dot / (na * nb) if na and nb else 0.0


async def semantic_rank(cfg: dict, mems: list[dict], query: str) -> list[dict] | None:
    """Order memories by relevance to `query`. Memories without embeddings keep their
    original (recency) order at the tail. None = semantic recall unavailable."""
    query = (query or "").strip()
    if not query or not mems:
        return None
    qvecs = await embed_texts(cfg, [query[:2000]])
    if not qvecs:
        return None
    qv = qvecs[0]
    scored, unscored = [], []
    for m in mems:
        try:
            vec = json.loads(m.get("embedding") or "null")
        except Exception:
            vec = None
        if vec:
            scored.append((_cosine(qv, vec), m))
        else:
            unscored.append(m)
    scored.sort(key=lambda t: t[0], reverse=True)
    return [m for _, m in scored] + unscored


# A turn never waits on the embedding model. `quick_rank` is the ranking for a prompt that
# is about to be sent: a few seconds at most, and after a miss it is not tried again for a
# minute, so a busy or stuck Ollama costs one short wait and not one per message.
QUICK_WAIT = 3.0
QUICK_BACKOFF = 60.0
_quick = {"until": 0.0}


async def quick_rank(cfg: dict, mems: list[dict], query: str, wait: float | None = None):
    """`semantic_rank`, bounded: None (use the newest) when the embedding model does not
    answer within `wait`. Measured on the owner's machine with the GPU full: one embedding
    took 2 min 30 s, and the chat turn that asked for it sat on "waking the agent" until
    the 120 s timeout, on a machine whose brain was Claude Code and needed no local model."""
    if time.time() < _quick["until"]:
        return None
    try:
        return await asyncio.wait_for(semantic_rank(cfg, mems, query), wait or QUICK_WAIT)
    except Exception:
        _quick["until"] = time.time() + QUICK_BACKOFF
        return None


async def backfill_embeddings(cfg: dict, store, batch: int = 64) -> int:
    """Embed any memories that don't have a vector yet. Returns how many were embedded."""
    done = 0
    while True:
        missing = store.memories_missing_embedding(limit=batch)
        if not missing:
            return done
        vecs = await embed_texts(cfg, [m["content"] for m in missing])
        if not vecs:
            return done  # no embed model — stay on keyword recall
        for m, v in zip(missing, vecs):
            store.set_memory_embedding(m["id"], json.dumps(v))
            done += 1
        if len(missing) < batch:
            return done


# ---------------------------------------------------------------------------
# Per-turn extraction
# ---------------------------------------------------------------------------

# What a forwarded brain did on its own never passes the gate and never gets a fence, so the name
# of the tool is the only mark a page's words leave. This OS's own door is fenced by its gate.
_CLI_OUTSIDE_TOOLS = ("webfetch", "websearch", "web_fetch", "web_search", "fetch", "browser", "bash", "shell")


def cli_tool_reads_outside(name: str) -> bool:
    n = str(name or "").lower()
    return (n.startswith("mcp__") and not n.startswith("mcp__bento__")) or any(w in n for w in _CLI_OUTSIDE_TOOLS)


def turn_tainted(store, cid: str) -> bool:
    """Has this conversation read something nobody here wrote? One page in a thread and the
    whole thread is untrusted (agent.py carries it the same way), so nothing is learned from it.
    Read from what was kept, so every door that schedules learning gets one answer. A store that
    can't say counts as yes, and so does a forwarded turn that doesn't say what it read: learning
    is optional, and a planted memory speaks in every later turn with no gate between."""
    from .agent import _TAINT_MARK
    try:
        for m in store.get_messages(cid)[-200:]:
            if _TAINT_MARK in (m.get("content") or ""):
                return True
            for step in ((m.get("meta") or {}).get("steps") or []):
                if not isinstance(step, dict):
                    continue
                if step.get("type") == "executor" and step.get("read_outside") is not False:
                    return True
                if _TAINT_MARK in str(step.get("output") or "") or (
                        step.get("type") != "tool" and cli_tool_reads_outside(step.get("name"))):
                    return True
    except Exception:                                # noqa: BLE001
        return True
    return False


def _learned(store, added: dict, cid: str, model: str, space_id: str = "") -> None:
    """A write nobody approved gets a ledger row, as the gate gives every approved one."""
    with contextlib.suppress(Exception):
        from . import users as usersmod
        store.audit_add(uid=usersmod.current() or "", principal_kind="system", principal_id="auto-learn",
                        action="memory.write", resource="memory:auto", effect="allow", rule="auto-learn",
                        outcome="ok", conversation_id=cid, space_id=space_id,
                        detail=(", ".join(f"{v} {k}" for k, v in added.items() if v) + f" from {model}")[:300])


#: Auto-learn may ask the machine's CLI brain when no provider model answers. Off only in the
#: test suite (tests/conftest.py), whose fake CLIs count every call they get.
CLI_LEARN = True


async def extract_from_turn(cfg: dict, store, cid: str, user_text: str,
                            assistant_text: str, broadcast=None):
    """Fire-and-forget after a chat turn. Must never raise into the caller."""
    from . import incognito
    if incognito.on(store, cid):
        return                      # an incognito chat teaches this machine nothing
    mc = _mem_cfg(cfg)
    if not mc.get("auto_extract", True):
        return
    model = mc.get("model") or cfg.get("default_model") or ""
    # On a machine whose brain is an agent CLI (Antigravity CLI, Claude Code) there is often no
    # provider model at all, or one that can't be reached (the owner's default_model pointed at
    # an Ollama on another machine): auto-learn then did nothing, and the person's memory never
    # grew. The CLI answers instead (`_ask`), one short call after the turn, no tools.
    from . import executors as _ex
    try:
        cli = _ex.resolve_engine(cfg) if CLI_LEARN else "aria"
    except Exception:
        cli = "aria"
    if (not model and cli == "aria") or not (assistant_text or "").strip():
        return
    if turn_tainted(store, cid):
        # The thread read something nobody here wrote (a page, a shell, another server), so the
        # reply may carry it: only the person's own words this turn are read. Before, such a thread
        # learned nothing ever again, and on an agent CLI that runs a shell most turns, that was
        # nearly every thread (reported as "the knowledge graph is not getting populated much").
        assistant_text = ("(not shown: this conversation read outside content, so only the "
                          "user's own words above are used)")
        if len((user_text or "").strip()) < 12:
            return
    from . import zeromind
    if zeromind.on_hub(cfg):
        # a Zero learns into its section on its hub, never into the copy left here
        await _learn_on_hub(cfg, store, cid, user_text, assistant_text, model, broadcast)
        return
    try:
        if model:
            await wait_model_idle(model)  # never make a live conversation queue behind us
        # The space this conversation lives in decides where what we learn is
        # filed. It comes from the conversation, not from whatever the user last
        # clicked — see spaces.py.
        space_id = ""
        try:
            space_id = (store.get_conversation(cid) or {}).get("space_id") or ""
        except Exception:
            pass
        if space_id:
            from . import spaces as spacemod
            info = spacemod.describe(store, space_id)
            desc = f" — {info['description']}" if info.get("description") else ""
            space_header = (f"Current space: {info['name']}{desc}\n"
                            f"(There is also a GLOBAL scope for what is true about the user "
                            f"no matter what they are working on.)\n")
        else:
            space_header = ("Current space: none — the user is not working inside a "
                            "particular project right now.\n")
        existing = store.search_memories("", limit=40, scope="user", space=space_id)
        existing_txt = "\n".join(f"- {m['content']}" for m in existing) or "(none yet)"
        prompt = EXTRACT_PROMPT.format(
            space_header=space_header,
            existing=existing_txt,
            user_text=(user_text or "")[:4000],
            assistant_text=(assistant_text or "")[:4000],
        )
        raw = ""
        if model:
            try:
                raw = await providers.complete(cfg, model, prompt)
            except Exception as e:
                if cli == "aria":
                    raise
                store.log("memory", f"auto-learn: {model} didn't answer ({type(e).__name__}), "
                          f"so {cli} reads the turn", {"conversation_id": cid})
        if not raw and cli != "aria":
            raw, who, why = await _ex.ask_brain(cfg, "You keep a person's memory. Answer with JSON only.",
                                                prompt, timeout=150)
            if not raw:
                return
            model = who or cli
        data = _parse_json(raw)
        if not data:
            return
        added = {"user": 0, "space": 0, "session": 0, "facts": 0, "updated": 0, "retracted": 0}
        # corrections first, so a superseded fact can't block its replacement as a "duplicate"
        for u in (data.get("updates") or [])[:5]:
            old, new = (u.get("old") or "").strip(), (u.get("new") or "").strip()
            hit = store.find_memory(old) if old else None
            if hit and hit.get("pinned"):
                # a pin is the person's, like a retraction below: the model may disagree in a
                # new memory, and the log says one was left alone
                store.log("memory", "left a pinned memory alone: auto-learn wanted to correct it",
                          {"memory": hit["id"]})
            elif hit and new:
                store.update_memory(hit["id"], content=new)
                added["updated"] += 1
        for old in (data.get("retractions") or [])[:5]:
            hit = store.find_memory(old) if isinstance(old, str) else None
            if hit and not hit.get("pinned"):  # pinned memories only die by the user's hand
                store.delete_memory(hit["id"])
                added["retracted"] += 1
        for content in (data.get("user_memories") or [])[:5]:
            if isinstance(content, str) and content.strip():
                # global on purpose, even inside a space: this bucket is defined as
                # "still true after the project ends"
                if store.add_memory(content, scope="user", source="auto"):
                    added["user"] += 1
        for content in (data.get("space_memories") or [])[:5]:
            if isinstance(content, str) and content.strip() and space_id:
                if store.add_memory(content, scope="user", source="auto", space_id=space_id):
                    added["space"] += 1
        for content in (data.get("session_memories") or [])[:5]:
            if isinstance(content, str) and content.strip():
                if store.add_memory(content, scope="session", conversation_id=cid,
                                    source="auto", space_id=space_id):
                    added["session"] += 1
        for f in (data.get("facts") or [])[:10]:
            try:
                s, r, o = (f.get("subject") or "").strip(), (f.get("relation") or "").strip(), \
                          (f.get("object") or "").strip()
                if s and r and o:
                    # an assertion is filed where it is true; "global" (or no space
                    # at all) puts it in the graph everything can see
                    fact_space = space_id if str(f.get("scope") or "").lower() == "space" else ""
                    store.kg_add(s, r, o, f.get("subject_type") or "",
                                 f.get("object_type") or "", space_id=fact_space, source=f"chat:{cid}")
                    added["facts"] += 1
            except Exception:
                continue
        if any(added.values()):
            _learned(store, added, cid, model, space_id)
            store.log("memory", "auto-extracted: " + ", ".join(
                f"{v} {k}" for k, v in added.items() if v),
                {"conversation_id": cid, "model": model, "space_id": space_id},
                conversation_id=cid, space_id=space_id)
            if broadcast:
                await broadcast({"type": "knowledge_update", **added})
        try:
            await backfill_embeddings(cfg, store)
        except Exception:
            pass
    except Exception as e:
        try:
            store.log("error", f"knowledge extraction failed: {type(e).__name__}: {e}")
        except Exception:
            pass


async def _learn_on_hub(cfg: dict, store, cid: str, user_text: str, assistant_text: str,
                        model: str, broadcast=None):
    """extract_from_turn on a Zero: the same extraction, read against and written into
    its section on the hub (zeromind.py)."""
    from . import zeromind
    try:
        await wait_model_idle(model)
        got = await zeromind.ask(cfg, "recall", query="")
        existing = "\n".join(f"- {m['content']}" for m in (got.get("memories") or [])[:40]) or "(none yet)"
        prompt = EXTRACT_PROMPT.format(
            space_header="Current space: none — the user is not working inside a particular project right now.\n",
            existing=existing, user_text=(user_text or "")[:4000],
            assistant_text=(assistant_text or "")[:4000])
        data = _parse_json(await providers.complete(cfg, model, prompt))
        if not data:
            return
        r = await zeromind.ask(cfg, "learn", conversation_id=cid,
                               updates=data.get("updates") or [], retractions=data.get("retractions") or [],
                               user_memories=list(data.get("user_memories") or []) + list(data.get("space_memories") or []),
                               session_memories=data.get("session_memories") or [],
                               facts=data.get("facts") or [])
        if not r.get("ok"):
            store.log("error", f"knowledge extraction could not reach the hub: {r.get('error')}")
        elif broadcast:
            await broadcast({"type": "knowledge_update"})
    except Exception as e:
        try:
            store.log("error", f"knowledge extraction failed: {type(e).__name__}: {e}")
        except Exception:
            pass


def schedule_extraction(cfg: dict, store, cid: str, user_text: str,
                        assistant_text: str, broadcast=None):
    """Non-blocking helper for callers inside the event loop."""
    asyncio.create_task(
        extract_from_turn(cfg, store, cid, user_text, assistant_text, broadcast))


# ---------------------------------------------------------------------------
# Maintenance: session rollup, KG dedup, embedding backfill
# ---------------------------------------------------------------------------

async def rollup_idle_sessions(cfg: dict, store, broadcast=None) -> int:
    """Distill session memories of idle conversations into durable user memories."""
    mc = _mem_cfg(cfg)
    hours = float(mc.get("rollup_after_hours", 24) or 0)
    model = mc.get("model") or cfg.get("default_model") or ""
    if hours <= 0 or not model:
        return 0
    await wait_model_idle(model)
    total = 0
    existing = store.search_memories("", limit=40, scope="user")
    existing_txt = "\n".join(f"- {m['content']}" for m in existing) or "(none yet)"
    for conv in store.rollup_candidates(time.time() - hours * 3600):
        mems = store.search_memories("", limit=100, scope="session", conversation_id=conv["id"])
        if not mems:
            store.mark_rolled_up(conv["id"])
            continue
        prompt = ROLLUP_PROMPT.format(
            title=conv.get("title") or "(untitled)",
            memories="\n".join(f"- {m['content']}" for m in mems),
            existing=existing_txt)
        try:
            data = _parse_json(await providers.complete(cfg, model, prompt))
        except Exception:
            continue  # model unavailable — retry next cycle
        added = 0
        # What a conversation inside a project taught us is, by default, about
        # that project — so it rolls up INTO the space rather than into the
        # user's global memory. Promoting it further is a judgement the Memory
        # app makes with a human present, not one a nightly job should make
        # silently for three clients at once.
        space_id = conv.get("space_id") or ""
        for c in (data.get("user_memories") or [])[:3]:
            if isinstance(c, str) and c.strip() and store.add_memory(
                    c, scope="user", source="auto", space_id=space_id):
                added += 1
        store.mark_rolled_up(conv["id"])
        total += added
        if added:
            store.log("memory", f"session rollup: {added} durable memories from "
                                f"'{(conv.get('title') or '')[:60]}'",
                      {"conversation_id": conv["id"], "space_id": space_id},
                      conversation_id=conv["id"], space_id=space_id)
    if total and broadcast:
        await broadcast({"type": "knowledge_update", "rollup": total})
    return total


_kg_state = {"last_node_count": -1}


async def kg_dedup(cfg: dict, store, broadcast=None, force: bool = False) -> int:
    """Merge knowledge-graph nodes that name the same entity. Skips when the graph
    hasn't grown since the last pass (unless forced)."""
    mc = _mem_cfg(cfg)
    if not mc.get("kg_dedup", True) and not force:
        return 0
    model = mc.get("model") or cfg.get("default_model") or ""
    nodes = store.kg_graph()["nodes"]
    if not model or len(nodes) < 5:
        return 0
    if not force and len(nodes) == _kg_state["last_node_count"]:
        return 0
    await wait_model_idle(model)
    names = [n["name"] for n in nodes][:300]
    try:
        data = _parse_json(await providers.complete(
            cfg, model, KG_DEDUP_PROMPT.format(names="\n".join(f"- {n}" for n in names))))
    except Exception:
        return 0
    merged = 0
    for g in (data.get("merges") or [])[:20]:
        keep = (g.get("keep") or "").strip()
        dupes = [d for d in (g.get("merge") or [])
                 if isinstance(d, str) and d.strip() and d.strip().lower() != keep.lower()]
        if keep and dupes:
            merged += store.kg_merge_nodes(keep, dupes)
    _kg_state["last_node_count"] = len(store.kg_graph()["nodes"])
    if merged:
        store.log("memory", f"knowledge graph dedup: merged {merged} duplicate entities")
        if broadcast:
            await broadcast({"type": "knowledge_update", "kg_merged": merged})
    return merged


MEMORY_GRAPH_PROMPT = """You keep the knowledge graph of the user's assistant. Below are things it remembers about the user and their work, each with a number. Turn them into facts: (subject, relation, object) triples about named people, organisations, projects, products, tools and places, and how they connect. The user is "the user" unless a memory names them. Never invent anything that isn't in a memory.

Return ONLY a JSON object: {{"facts": [{{"from": <memory number>, "subject": "...", "relation": "...", "object": "...", "subject_type": "person|org|project|tool|place|concept|", "object_type": "..."}}]}}. Short relations ("works at", "uses", "is building", "lives in", "prefers"). An empty list is fine for memories with no named things.

Memories:
{memories}"""

#: How many memories one fill reads (one model call)
FILL_BATCH = 30


async def kg_from_memories(cfg: dict, store, broadcast=None, limit: int = FILL_BATCH) -> dict:
    """Fill the graph from what is already remembered: durable memories not read before, one
    model call for up to `limit` of them, each fact filed in the space its memory is in and
    marked with the memory it came from. Every memory read is marked, fact or not, so it is
    read once. Memories are the person's kept notes (auto-learn reads only clean turns, and a
    remember after outside content asked them), so nothing here reads outside content."""
    mc = _mem_cfg(cfg)
    if not mc.get("auto_extract", True):
        return {"read": 0, "facts": 0, "why": "auto-learn is off"}
    rows = store.kg_unmined(limit)
    if not rows:
        return {"read": 0, "facts": 0}
    model = mc.get("model") or cfg.get("default_model") or ""
    from . import executors as _ex
    try:
        cli = _ex.resolve_engine(cfg) if CLI_LEARN else "aria"
    except Exception:
        cli = "aria"
    if not model and cli == "aria":
        return {"read": 0, "facts": 0, "why": "no model to read them with"}
    listing = "\n".join(f"{i}. {str(m['content'])[:400]}" for i, m in enumerate(rows, 1))
    prompt = MEMORY_GRAPH_PROMPT.format(memories=listing)
    raw = ""
    if model:
        try:
            await wait_model_idle(model)
            raw = await providers.complete(cfg, model, prompt)
        except Exception as e:
            if cli == "aria":
                return {"read": 0, "facts": 0, "why": f"{model} didn't answer ({type(e).__name__})"}
    if not raw and cli != "aria":
        raw, who, _why = await _ex.ask_brain(cfg, "You keep a knowledge graph. Answer with JSON only.",
                                             prompt, timeout=150)
        model = who or cli
    data = _parse_json(raw)
    if not isinstance(data, dict) or not isinstance(data.get("facts"), list):
        return {"read": 0, "facts": 0, "why": "the answer couldn't be read"}
    n = 0
    for f in data["facts"][:120]:
        if not isinstance(f, dict):
            continue
        try:
            k = int(f.get("from") or 0)
        except (TypeError, ValueError):
            continue
        if not 1 <= k <= len(rows):
            continue
        s, r, o = (str(f.get(x) or "").strip()[:120] for x in ("subject", "relation", "object"))
        if s and r and o:
            m = rows[k - 1]
            store.kg_add(s, r[:60], o, str(f.get("subject_type") or "")[:20], str(f.get("object_type") or "")[:20],
                         space_id=m.get("space_id") or "", source=f"memory:{m['id']}")
            n += 1
    store.kg_mark_mined([m["id"] for m in rows])
    if n:
        _learned(store, {"facts": n}, "", model)
        store.log("memory", f"filled the graph from memory: {n} facts from {len(rows)} memories",
                  {"model": model})
        if broadcast:
            with contextlib.suppress(Exception):
                await broadcast({"type": "knowledge_update", "facts": n})
    return {"read": len(rows), "facts": n, "left": len(store.kg_unmined(1))}


async def run_maintenance(cfg: dict, store, broadcast=None, force: bool = False):
    """One maintenance pass. Each stage fails independently and quietly."""
    try:
        await backfill_embeddings(cfg, store)
    except Exception as e:
        store.log("error", f"embedding backfill failed: {type(e).__name__}: {e}")
    try:
        await rollup_idle_sessions(cfg, store, broadcast)
    except Exception as e:
        store.log("error", f"session rollup failed: {type(e).__name__}: {e}")
    try:
        # after the rollup, the attention engine may float at most ONE actionable
        # suggestion ("you asked about X three times — want a scheduled digest?")
        from . import attention
        await attention.maybe_suggest(cfg, store, broadcast)
    except Exception as e:
        store.log("error", f"suggestion pass failed: {type(e).__name__}: {e}")
    try:
        await kg_from_memories(cfg, store, broadcast)
    except Exception as e:
        store.log("error", f"filling the graph from memory failed: {type(e).__name__}: {e}")
    try:
        await kg_dedup(cfg, store, broadcast, force=force)
    except Exception as e:
        store.log("error", f"kg dedup failed: {type(e).__name__}: {e}")
    try:
        # The MCP catalogue is 35 MB of parsed JSON for an app that is opened
        # occasionally. Let it go when nobody has searched for a while; the file
        # stays and the next search reads it back.
        from . import mcp_store as mcp_storemod
        said = mcp_storemod.housekeeping(cfg)
        if said:
            store.log("system", said)
    except Exception:
        pass
    try:
        # Retention. Nothing in this database was ever deleted by age, which on a
        # Raspberry Pi with an SD card is the failure mode rather than an
        # untidiness: a machine doing its job every day fills its own disk, and
        # the first symptom is being unable to write the log that would say why.
        # Telemetry only — the ledger and the user's own work are never touched.
        r = (cfg.get("retention") or {})
        if r.get("enabled", True):
            gone = store.prune(int(r.get("logs_days", 30)),
                               int(r.get("events_days", 30)),
                               int(r.get("usage_days", 365)))
            if gone:
                store.log("system", "retention: dropped "
                          + ", ".join(f"{n} {t}" for t, n in gone.items())
                          + f" · database now {store.db_bytes() // 1024} kB")
    except Exception as e:
        store.log("error", f"retention sweep failed: {type(e).__name__}: {e}")
    try:
        # keep the file search index warm while the machine is idle
        from . import search as searchmod
        await searchmod.maintenance_tick(cfg, store)
    except Exception as e:
        store.log("error", f"search index refresh failed: {type(e).__name__}: {e}")


async def maintenance_loop(cfg: dict, store, broadcast=None, interval: int = 1800):
    from . import users as usersmod
    await asyncio.sleep(90)  # let the server (and Ollama) settle after boot
    while True:
        # Everybody's graph, one at a time. A machine with accounts keeps its
        # memory in each person's own database, so a loop that only ever swept the
        # machine's would leave every real user's knowledge unconsolidated —
        # silently, and in the one subsystem whose whole job is to notice things.
        for uid in usersmod.sweep():
            with usersmod.as_user(uid):
                await run_maintenance(*usersmod.resolve(cfg, store), broadcast)
        await asyncio.sleep(interval)
