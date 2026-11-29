"""A dataset in the Bento Registry: its rows, its tags, and the claims its publisher makes.

Asked for as "users can post the datasets with tags like stages and reports … very important
to ask and say the claims of the data and the data licence, also disclaimer". A dataset is a
Train dataset (slm.py: prompt/response rows) published as `bento-dataset/1`. What makes it
different from an app is that nobody can check data the way a scan checks code, so the
listing carries what the publisher CLAIMS about it, asked field by field and signed with it:

- **where it came from** (`origin`): written or collected by them, written by an AI (which
  model), taken from a public source (which, under which licence), recorded by devices, or a mix;
- **personal data**: none, removed, or with consent;
- **how it was checked**: by hand, spot-checked, or not;
- **the licence it is shared under**, from a closed list of data licences;
- **that they have the right to share it** under that licence;
- what it is for, and what it is known not to do well.

Five rules keep the claims honest:
- Every claim is asked; a missing one stops the publish (`problems`), on this machine and again
  on the registry's side.
- A licence must fit its source: share-alike stays share-alike, non-commercial stays
  non-commercial, and a source whose licence isn't known can't be republished (`fits`).
- "No personal data" is checked against the rows: an email or a phone number in them stops it.
- The claims are the publisher's words and every face says so. Bento checks the file for
  secrets and personal details; it can't verify where the data came from or who owns it.
- The disclaimer is the publisher's, and Bento's own terms go beside it (apppublish.BENTO_CLAUSE).

Stdlib only, no HTTP and no asyncio: `bento registry push dataset` runs it with the server down.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

FORMAT = "bento-dataset/1"
MAX_TAGS = 8
TAG = re.compile(r"^[a-z0-9][a-z0-9-]{0,23}$")
#: Offered on the card; any other tag of the same shape is allowed too.
TAG_SUGGESTIONS = ("training", "evaluation", "stage", "reports", "devices", "chat",
                   "classification", "extraction", "summaries", "synthetic", "support", "finance")

ORIGINS = {
    "made-by-me": "written or collected by the publisher",
    "ai-generated": "written by an AI model",
    "public-source": "taken from a public dataset",
    "device-readings": "recorded by devices",
    "mixed": "a mix of sources",
}
PERSONAL = {
    "none": "holds no personal data",
    "removed": "had personal data removed (anonymised)",
    "consented": "holds personal data shared with the people's consent",
}
CHECKED = {
    "by-hand": "checked by hand, row by row",
    "spot-checked": "spot-checked",
    "not-checked": "not checked",
}

# A data licence's three properties: credit needed, share-alike, non-commercial.
LICENCES = {
    "CC0-1.0":             {"words": "CC0 (public domain)", "credit": False, "sa": False, "nc": False},
    "PDDL-1.0":            {"words": "Open Data Commons PDDL (public domain)", "credit": False, "sa": False, "nc": False},
    "CC-BY-4.0":           {"words": "Creative Commons Attribution 4.0", "credit": True, "sa": False, "nc": False},
    "ODC-By-1.0":          {"words": "Open Data Commons Attribution", "credit": True, "sa": False, "nc": False},
    "CDLA-Permissive-2.0": {"words": "Community Data License Agreement, Permissive 2.0", "credit": True, "sa": False, "nc": False},
    "MIT":                 {"words": "MIT", "credit": True, "sa": False, "nc": False},
    "Apache-2.0":          {"words": "Apache 2.0", "credit": True, "sa": False, "nc": False},
    "CC-BY-SA-4.0":        {"words": "Creative Commons Attribution-ShareAlike 4.0", "credit": True, "sa": True, "nc": False},
    "ODbL-1.0":            {"words": "Open Database License", "credit": True, "sa": True, "nc": False},
    "CDLA-Sharing-1.0":    {"words": "Community Data License Agreement, Sharing 1.0", "credit": True, "sa": True, "nc": False},
    "CC-BY-NC-4.0":        {"words": "Creative Commons Attribution-NonCommercial 4.0", "credit": True, "sa": False, "nc": True},
    "CC-BY-NC-SA-4.0":     {"words": "Creative Commons Attribution-NonCommercial-ShareAlike 4.0", "credit": True, "sa": True, "nc": True},
}
_ALIAS = {k.lower(): k for k in LICENCES}
_ALIAS.update({"cc0": "CC0-1.0", "pddl": "PDDL-1.0", "cc-by-4": "CC-BY-4.0", "odc-by": "ODC-By-1.0",
               "cdla-permissive-2": "CDLA-Permissive-2.0", "cdla-permissive-2.0": "CDLA-Permissive-2.0",
               "mit": "MIT", "apache-2.0": "Apache-2.0", "apache2": "Apache-2.0", "cc-by-sa-4": "CC-BY-SA-4.0",
               "odbl": "ODbL-1.0", "cdla-sharing-1": "CDLA-Sharing-1.0", "cc-by-nc-4": "CC-BY-NC-4.0",
               "cc-by-nc-sa-4": "CC-BY-NC-SA-4.0"})

DEFAULT_DISCLAIMER = (
    "{name} is shared \"as is\", without warranty of any kind. Its publisher makes no promise "
    "that it is accurate, complete, current, free of bias or fit for any purpose, and is not "
    "liable for any loss, damage or cost arising from using it or anything made or trained with "
    "it, including models that learn its mistakes. The claims on this listing about where the "
    "data came from, its licence and personal data are the publisher's own. Check the licence "
    "before you use it, and use it at your own risk.")

_CTL = re.compile(r"[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f-\u009f‪-‮⁦-⁩]")
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE = re.compile(r"(?<![\w.])\+?\d[\d ()-]{8,}\d(?![\w.])")
_HARMLESS_EMAIL = re.compile(r"@(example\.(com|org|net))$", re.I)


def _text(v, cap: int) -> str:
    return _CTL.sub("", str(v or "")).strip()[:cap]


def licence_id(v: str) -> str:
    """A licence name as the list spells it, or '' when it isn't one we know."""
    s = (v or "").strip()
    return _ALIAS.get(s.lower().replace("_", "-"), "")


def clean_tags(tags) -> tuple[list[str], list[str]]:
    """(the tags kept, the ones dropped with why)."""
    if isinstance(tags, str):
        tags = re.split(r"[,\s]+", tags)
    out, dropped = [], []
    for t in tags or []:
        t = str(t or "").strip().lower().lstrip("#")
        if not t:
            continue
        if not TAG.fullmatch(t):
            dropped.append(f"'{t[:30]}' (letters, digits and dashes, up to 24)")
        elif t not in out:
            out.append(t)
    if len(out) > MAX_TAGS:
        dropped += [f"'{t}' (at most {MAX_TAGS} tags)" for t in out[MAX_TAGS:]]
        out = out[:MAX_TAGS]
    return out, dropped


def suggest(meta: dict) -> dict:
    """What the dataset's own record says, so the card asks less. Every field stays the
    person's to confirm: a suggestion is never a claim until they publish it."""
    src, ref = meta.get("source") or "", meta.get("ref") or ""
    out: dict = {"origin": "", "model": "", "source": "", "source_licence": "", "tags": []}
    if src == "synthetic":
        out.update(origin="ai-generated", model=ref, tags=["training", "synthetic"])
    elif src == "hub":
        out.update(origin="public-source", source="https://huggingface.co/datasets/" + ref if ref else "",
                   tags=["training"])
    elif src == "devices":
        out.update(origin="device-readings", tags=["devices", "training"])
    elif src == "file":
        out.update(origin="made-by-me", tags=["training"])
    elif src == "registry":
        reg = (meta.get("how") or {}).get("registry") or {}
        out.update(origin="public-source", source="https://bentoboxos.com/registry/dataset/" + ref.split("/", 1)[-1].split("@")[0]
                   if ref else "", source_licence=reg.get("licence") or "", tags=["training"])
    return out


def hub_licence(repo: str) -> str:
    """The licence a Hugging Face dataset declares, through slm's Hub client, or ''."""
    from . import slm
    try:
        for d in slm.hub_search(repo, limit=5):
            if d["repo"] == repo:
                return licence_id(d.get("licence") or "") or (d.get("licence") or "")
    except Exception:                                             # noqa: BLE001
        return ""
    return ""


def clean_claims(raw: dict) -> dict:
    """The claims as they will be signed: a closed set, read field by field."""
    raw = raw if isinstance(raw, dict) else {}
    return {
        "origin": raw.get("origin") if raw.get("origin") in ORIGINS else "",
        "model": _text(raw.get("model"), 120),
        "source": _text(raw.get("source"), 300),
        "source_licence": licence_id(raw.get("source_licence") or "") or _text(raw.get("source_licence"), 60),
        "personal": raw.get("personal") if raw.get("personal") in PERSONAL else "",
        "checked": raw.get("checked") if raw.get("checked") in CHECKED else "",
        "licence": licence_id(raw.get("licence") or ""),
        "intended_use": _text(raw.get("intended_use"), 400),
        "limits": _text(raw.get("limits"), 600),
        "rights": raw.get("rights") is True,
    }


def fits(source_licence: str, licence: str) -> str:
    """'' when data under `source_licence` may be shared on under `licence`, else why not."""
    src = LICENCES.get(licence_id(source_licence))
    mine = LICENCES.get(licence)
    if not src:
        return ("the source's licence isn't one Bento knows, so it can't say this data may be shared again. "
                "Find the source's licence first")
    if not mine:
        return "choose the licence it's shared under"
    if src["sa"] and licence != licence_id(source_licence):
        return f"the source is share-alike ({src['words']}), so this must be shared under the same licence"
    if src["nc"] and not mine["nc"]:
        return f"the source is non-commercial ({src['words']}), so this must be non-commercial too"
    if src["credit"] and not mine["credit"]:
        return f"the source needs credit ({src['words']}), so it can't be shared under a licence that drops that"
    return ""


def problems(claims: dict, rows: list[dict] | None = None) -> list[str]:
    """Why these claims can't be published yet, in words. Empty when they can."""
    c = claims or {}
    out: list[str] = []
    if not c.get("origin"):
        out.append("say where the data came from")
    if c.get("origin") == "ai-generated" and not c.get("model"):
        out.append("name the AI model that wrote it")
    if c.get("origin") == "public-source":
        if not c.get("source"):
            out.append("name the public source it was taken from")
        why = fits(c.get("source_licence") or "", c.get("licence") or "")
        if why and c.get("licence"):
            out.append(why)
    if not c.get("personal"):
        out.append("say whether it holds personal data")
    if not c.get("checked"):
        out.append("say how it was checked")
    if not c.get("licence"):
        out.append("choose the licence it's shared under")
    if not c.get("intended_use"):
        out.append("say in a sentence what it's for")
    if not c.get("rights"):
        out.append("confirm you have the right to share it under that licence")
    if c.get("personal") == "none" and rows:
        hit = _personal_in(rows)
        if hit:
            out.append(f"you said it holds no personal data, but row {hit[0]} has {hit[1]}")
    return out


def _personal_in(rows: list[dict]) -> tuple[int, str] | None:
    for i, r in enumerate(rows, 1):
        for v in r.values():
            s = str(v or "")
            for m in _EMAIL.finditer(s):
                if not _HARMLESS_EMAIL.search(m.group(0)):
                    return i, "an email address"
            for m in _PHONE.finditer(s):
                if not re.fullmatch(r"\d+|\d{4}-\d{2}-\d{2}", m.group(0).strip()):
                    return i, "a phone number"
    return None


def words(claims: dict) -> list[str]:
    """The claims as sentences, for every face. Each is the publisher's, and says so."""
    c = claims or {}
    out = []
    if c.get("origin"):
        line = "Where it came from: " + ORIGINS[c["origin"]]
        if c.get("model"):
            line += f" ({c['model']}; that model's own terms may apply to what it writes)"
        if c.get("source"):
            line += f": {c['source']}" + (f", under {c['source_licence']}" if c.get("source_licence") else "")
        out.append(line)
    if c.get("personal"):
        out.append("Personal data: " + PERSONAL[c["personal"]])
    if c.get("checked"):
        out.append("Accuracy: " + CHECKED[c["checked"]])
    if c.get("licence"):
        lic = LICENCES[c["licence"]]
        extra = [w for w, on in (("credit the publisher", lic["credit"]), ("share changes alike", lic["sa"]),
                                 ("no commercial use", lic["nc"])) if on]
        out.append(f"Licence: {lic['words']} ({c['licence']})" + (": " + ", ".join(extra) if extra else ""))
    if c.get("intended_use"):
        out.append("For: " + c["intended_use"])
    if c.get("limits"):
        out.append("Known limits: " + c["limits"])
    if c.get("rights"):
        out.append("The publisher says they have the right to share it under this licence.")
    return out


# ---------------------------------------------------------------------------
# What the publisher chose, kept for the next publish
# ---------------------------------------------------------------------------

def _keep_path(home: Path, ident: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", ident or ""):
        raise ValueError("not a dataset id")
    return home / "registry" / "datasets" / f"{ident}.json"


def kept(home: Path, ident: str) -> dict:
    try:
        return json.loads(_keep_path(home, ident).read_text())
    except (OSError, ValueError):
        return {}


def keep(home: Path, ident: str, got: dict) -> dict:
    p = _keep_path(home, ident)
    p.parent.mkdir(parents=True, exist_ok=True)
    from .apppublish import clean_doc
    tags, _ = clean_tags(got.get("tags"))
    out = {"claims": clean_claims(got.get("claims") or {}), "tags": tags,
           "readme": clean_doc(got.get("readme") or "", "readme"),
           "disclaimer": clean_doc(got.get("disclaimer") or "", "disclaimer")}
    p.write_text(json.dumps(out, indent=1))
    return out


def form(home: Path, meta: dict) -> dict:
    """What the card shows: the kept answers, else suggestions from the dataset's record."""
    from .apppublish import BENTO_CLAUSE
    got = kept(home, meta["id"])
    sug = suggest(meta)
    claims = got.get("claims") or {k: sug[k] for k in ("origin", "model", "source", "source_licence")}
    if not got and sug["origin"] == "public-source" and meta.get("source") == "hub" and meta.get("ref"):
        claims["source_licence"] = hub_licence(meta["ref"])
    return {"id": meta["id"], "name": meta.get("name") or "", "rows": meta.get("rows") or 0,
            "claims": claims, "tags": got.get("tags") or sug["tags"], "readme": got.get("readme") or "",
            "disclaimer": got.get("disclaimer") or "",
            "default_disclaimer": DEFAULT_DISCLAIMER.format(name=meta.get("name") or "This dataset"),
            "bento_terms": BENTO_CLAUSE, "kept": bool(got),
            "choices": {"origin": ORIGINS, "personal": PERSONAL, "checked": CHECKED,
                        "licence": {k: v["words"] for k, v in LICENCES.items()}, "tags": list(TAG_SUGGESTIONS)}}


# ---------------------------------------------------------------------------
# The package
# ---------------------------------------------------------------------------

def package(base: Path, home: Path, ident: str) -> dict:
    """The dataset as it will be signed: rows, task, tags, claims, README and disclaimer.
    The claims are the ones kept by `keep` (what the person answered on the card)."""
    from . import slm
    from .apppublish import BENTO_CLAUSE
    meta = slm.dataset(base, ident)
    got = kept(home, ident)
    rows = []
    for r in slm.rows(base, ident):
        p, a = str(r.get("prompt") or ""), str(r.get("response") or "")
        if p:
            rows.append({"prompt": p, "response": a})
    name = meta.get("name") or "dataset"
    return {"format": FORMAT, "name": name, "description": meta.get("system") or "",
            "count": len(rows), "columns": ["prompt", "response"], "rows": rows,
            "tags": got.get("tags") or [], "claims": clean_claims(got.get("claims") or {}),
            "readme": got.get("readme") or "",
            "disclaimer": got.get("disclaimer") or DEFAULT_DISCLAIMER.format(name=name),
            "bento_terms": BENTO_CLAUSE}


def read_package(pkg: dict) -> tuple[list[dict], str]:
    """(rows, why not): the rows an installing machine takes, read field by field."""
    if pkg.get("format") != FORMAT:
        return [], "that isn't a dataset"
    rows = []
    for r in pkg.get("rows") or []:
        if isinstance(r, dict) and isinstance(r.get("prompt"), str) and r["prompt"].strip():
            rows.append({"prompt": _text(r["prompt"], 20000), "response": _text(r.get("response"), 20000)})
    return rows, ("" if rows else "the dataset has no rows")
