"""What a goal's study says, in the words and pictures a person reads first.

Reported with a picture of the Study tab: "the findings is all very verbatim, while that should be the background … analysis should
have a summary, some visual representation of what is found, and with data backing that can show more. Not thought from the
perspective of how the user experience should be." Fifty questions, each with a page of notes, in the order they were asked.

So the notes stay whole and go behind a press, and three things are made of them (never instead of them):

- **Each answer in a line** (`prompt`/`read`): what it is about, what it says in one sentence, its subject, and the numbers in it as a small
  picture when they are worth one. A few answers in one ask, and only the ones that have none yet.
- **What it all comes to** (`whole_prompt`/`read_whole`): one sentence for the goal, three to five findings with what each changes, and
  the subjects, so fifty questions are five names.
- **Every number is traced.** A number in a line, a finding or a picture has to be in the notes it is made from, or that line is the
  notes' own first sentence instead and that picture isn't there. A summary that makes a number up is worse than none.

What somebody found on a page is outside words: the AI that reads it has no tools (ask_fenced), its answer is read field by field, and the
page draws it as text. No HTTP and no asyncio: pursuitrun.Engine asks."""
from __future__ import annotations

import json
import re

from . import pursuit as pm
from .pursuit import para, plain

BATCH = 8                    # answers read in one ask
EACH = 1800                  # characters of each
MAX_BARS, MAX_POINTS, MAX_SUBJECTS = 8, 5, 7
_NUM = re.compile(r"\d[\d,\u00a0\u202f]*(?:\.\d+)?")


def _numbers(text: str) -> set[float]:
    out = set()
    for m in _NUM.findall(str(text or "")):
        try:
            out.add(float(re.sub(r"[,\u00a0\u202f]", "", m)))
        except ValueError:
            pass
    return out


def traced(line: str, notes: str) -> bool:
    """Whether every number in this line is in the notes. Counting on two hands ("three of the five") isn't a claim about the world."""
    have = _numbers(notes)
    return all(n in have or (n <= 10 and n == int(n)) for n in _numbers(line))


def _j(v, d):
    try:
        got = json.loads(v or "")
        return got if isinstance(got, type(d)) else d
    except (ValueError, TypeError):
        return d


def told(r: dict) -> dict:
    """What was made of one answer: {title, say, subject, figure}, {} when nothing has been yet."""
    return _j(r.get("told"), {})


def waiting(rows: list[dict]) -> list[dict]:
    return [r for r in rows if r["state"] == "done" and not r.get("told")]


# ---- each answer in a line -----------------------------------------------------------------------

def prompt(p: dict, rows: list[dict]) -> str:
    return (f"The goal: {p['title']}." + (f" Reached when: {p['target']}." if p["target"] else "") + "\n\nThese are notes somebody made for it. A busy person will read ONE line of each, and open the notes only "
            "if they want more.\n\n<found>\n" + "\n\n".join(f"<note id=\"{r['id']}\">\nQuestion: {plain(r['q'], 300)}\n{para(r['answer'], EACH)}\n</note>" for r in rows)
            + """
</found>

Answer with:
{"notes": [{"id": the note's id, "title": "what it is about, two to six plain words, no question", "say": "what it found, in one plain sentence of at most 24 words that somebody outside the field understands: the answer itself, no file names, addresses or code",
"subject": "the part of the goal it belongs to, one to three plain words, the same words for notes that belong together",
"figure": null, or {"title": "what is compared, in a few words", "unit": "%, $, days or whatever the numbers are, or empty", "items": [{"label": "one to three words", "n": the number}]}}]}
A figure only when two to eight numbers of ONE kind in ONE unit are worth seeing side by side (sizes, costs, rates, counts over time). Copy each number exactly as it is written in the note, and never work one out. Most notes have none.""")


def _figure(d, notes: str) -> dict | None:
    if not isinstance(d, dict) or not isinstance(d.get("items"), list):
        return None
    have, items = _numbers(notes), []
    for x in d["items"][:MAX_BARS]:
        n = pm.num(x.get("n")) if isinstance(x, dict) else None
        label = plain(x.get("label"), 24) if isinstance(x, dict) else ""
        if n is None or not label or abs(n) not in have:
            return None                                       # one number that isn't in the notes and the picture can't be trusted
        items.append({"label": label, "n": n})
    if len(items) < 2 or len({x["n"] for x in items}) < 2 or any(x["n"] < 0 for x in items):
        return None                                           # nothing to compare, or bars that would have to hang down
    return {"title": plain(d.get("title"), 70), "unit": plain(d.get("unit"), 12), "items": items}


def read(reply: str, rows: list[dict]) -> dict[int, dict] | None:
    d = pm._object(reply)
    if not d or not isinstance(d.get("notes"), list):
        return None
    by, out = {str(r["id"]): r for r in rows}, {}
    for x in d["notes"]:
        r = by.get(str(x.get("id"))) if isinstance(x, dict) else None
        if not r:
            continue
        say = plain(x.get("say"), 220)
        out[r["id"]] = {"title": plain(x.get("title"), 60), "say": say if say and traced(say, r["answer"]) else "", "subject": plain(x.get("subject"), 32), "figure": _figure(x.get("figure"), r["answer"])}
    return out or None


def keep(store, rows: list[dict], got: dict[int, dict]) -> None:
    """What was read of these. One it left out is marked read too, so it isn't asked about at every look."""
    for r in rows:
        store.db.execute("UPDATE pursuit_study SET told=? WHERE id=?", (json.dumps(got.get(r["id"]) or {"title": "", "say": "", "subject": "", "figure": None}), r["id"]))
    store.db.commit()


# ---- what it all comes to ------------------------------------------------------------------------

def line_of(r: dict) -> str:
    from .pursuitstudy import first_words
    return told(r).get("say") or first_words(r["answer"])


def due(p: dict, rows: list[dict]) -> bool:
    """There is something to put together, or enough new since it was."""
    done = sum(r["state"] == "done" for r in rows)
    n = int(_j(p.get("found"), {}).get("n") or 0)
    return done >= 2 and (not n or done - n >= 3)


def whole_prompt(p: dict, rows: list[dict]) -> str:
    done = [r for r in rows if r["state"] == "done"]
    figs = [r["id"] for r in done if told(r).get("figure")]
    return (f"The goal: {p['title']}." + (f" Reached when: {p['target']}." if p["target"] else "") + (f"\nHow it is being done: {plain(p['approach'], 500)}" if p["approach"] else "")
            + "\n\nEverything the study found, one line each:\n<found>\n" + "\n".join(f"[{r['id']}] ({told(r).get('subject') or 'other'}) {line_of(r)}" for r in done) + "\n</found>\n"
            + (f"These have a picture of their numbers: {', '.join(map(str, figs))}\n" if figs else "")
            + """
The person wants to know in five seconds what all this says about THEIR goal. Answer with:
{"headline": "the one thing the study says about reaching this goal, in one plain sentence of at most 22 words",
"points": [{"title": "the finding in three to eight plain words", "say": "one plain sentence, at most 26 words, with the number that carries it", "so": "what it changes in what is done, at most 16 words", "from": [ids it rests on]}],
"subjects": [{"name": "one to three plain words", "say": "what the study says about this part, one sentence of at most 20 words", "ids": [every id that belongs to it]}]}
Three to five points, the ones that decide something, most important first: a hard limit, what works, what doesn't, what it costs. Prefer ones with a picture when they matter as much. At most seven subjects, and every id in exactly
one. Use only numbers written above. Plain words: no file names, addresses, code, or names of the notes.""")


def read_whole(reply: str, rows: list[dict]) -> dict | None:
    d = pm._object(reply)
    if not d or not plain(d.get("headline"), 240):
        return None
    done = {r["id"]: r for r in rows if r["state"] == "done"}
    everything = "\n".join(line_of(r) + "\n" + r["answer"] for r in done.values())
    head = plain(d["headline"], 240)
    if not traced(head, everything):
        return None

    def ids(v) -> list[int]:
        return [i for i in dict.fromkeys(int(x) for x in (v if isinstance(v, list) else []) if str(x).lstrip("-").isdigit()) if i in done]
    points = []
    for x in d.get("points") if isinstance(d.get("points"), list) else []:
        at = ids(x.get("from")) if isinstance(x, dict) else []
        notes = "\n".join(done[i]["answer"] for i in at)
        say = plain(x.get("say"), 240) if at else ""
        so = plain(x.get("so"), 160) if at else ""
        if say and plain(x.get("title"), 80) and traced(f"{x.get('title')} {say} {so}", notes + "\n" + line_text(done, at)):
            points.append({"title": plain(x["title"], 80), "say": say, "so": so, "from": at})
    if not points:
        return None
    used, subjects = set(), []
    for x in d.get("subjects") if isinstance(d.get("subjects"), list) else []:
        at = [i for i in ids(x.get("ids")) if i not in used] if isinstance(x, dict) else []
        if at and plain(x.get("name"), 32) and len(subjects) < MAX_SUBJECTS:
            used |= set(at)
            say = plain(x.get("say"), 200)
            subjects.append({"name": plain(x["name"], 32), "say": say if traced(say, everything) else "", "ids": at})
    return {"n": len(done), "headline": head, "points": points[:MAX_POINTS], "subjects": subjects}


def line_text(done: dict, at: list[int]) -> str:
    return "\n".join(line_of(done[i]) for i in at)


# ---- what is drawn -------------------------------------------------------------------------------

def view(p: dict, rows: list[dict]) -> dict:
    """{headline, points, subjects, lost, waits}: the study as it is read. Every question is in one subject; the ones it couldn't find out are on
    their own, because that is a finding too."""
    f, done = _j(p.get("found"), {}), [r for r in rows if r["state"] == "done"]
    figs = {r["id"]: told(r)["figure"] for r in done if told(r).get("figure")}
    live, used, subjects = {r["id"] for r in done}, set(), []
    for s in f.get("subjects") or []:
        at = [i for i in s["ids"] if i in live and i not in used]
        used |= set(at)
        if at:
            subjects.append({"name": s["name"], "say": s["say"], "ids": at})
    # what came after it was put together goes where its own subject is, or on its own
    for r in done:
        if r["id"] not in used:
            name = told(r).get("subject") or ""
            s = next((x for x in subjects if name and x["name"].lower() == name.lower()), None)
            if s:
                s["ids"].append(r["id"])
            else:
                rest = next((x for x in subjects if x["name"] == "Also found"), None)
                if not rest:
                    rest = {"name": "Also found", "say": "", "ids": []}
                    subjects.append(rest)
                rest["ids"].append(r["id"])
    subjects.sort(key=lambda s: s["name"] == "Also found")
    points, shown = [], set()
    for x in f.get("points") or []:
        fig = next((i for i in x["from"] if i in figs and i not in shown), 0)
        shown.add(fig)
        points.append({**x, "from": [i for i in x["from"] if i in live], "figure": figs.get(fig)})
    return {"headline": f.get("headline") or "", "points": points, "subjects": subjects if f.get("headline") else [], "lost": [r["id"] for r in rows if r["state"] == "none"],
            "waits": len(waiting(rows)) + (1 if due(p, rows) else 0)}


def text(p: dict, rows: list[dict]) -> str:
    """The same for the terminal, a phone and the lead."""
    v, by = view(p, rows), {r["id"]: r for r in rows}
    if not v["headline"]:
        return ""
    out = [v["headline"], ""]
    for x in v["points"]:
        out.append(f"- {x['title']}: {x['say']}" + (f" So: {x['so']}" if x["so"] else ""))
        if x["figure"]:
            out.append("    " + ", ".join(f"{i['label']} {pm.num_words(i['n'])}{x['figure']['unit'] if x['figure']['unit'] == '%' else ' ' + x['figure']['unit'] if x['figure']['unit'] else ''}" for i in x["figure"]["items"]))
    if v["lost"]:
        out += ["", f"Nobody could find out: {'; '.join(told(by[i]).get('title') or plain(by[i]['q'], 90) for i in v['lost'][:6])}"]
    return "\n".join(out)
