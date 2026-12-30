"""Who reads a reel aloud: the narrator the person picked, another voice for a line, their own voice, or nobody.

Asked for as "it doesn't have an option to have speaker narration, which is missing" and "it should have different voices". Before
this a reel spoke only when a voice engine had been set up in Settings, and nothing on its page said so or let anybody choose.

The choice is on the reel (`voice`), cleaned by reel.py:
  {"by": "off"}                                     nobody
  {"by": "natural", "voice": "af_heart", ...}       a voice of an engine here (speech.py): natural, system, or a cloud one
  {"by": "take", "take": "song-….wav", "cuts": []}  one recording of all the lines: the person's own voice, or one a connected
                                                    service read. `of` says which lines it reads, so a changed line is never
                                                    spoken with the old words.
A shot may name a voice of its own (`voice`), so two people can talk. With no choice made, `default` answers: the voice set in
Settings, else a natural voice when it is here, else a Mac's own.
"""
from __future__ import annotations

import hashlib

#: who can read, and what it costs, in words
PAID = ("elevenlabs", "openai", "google")


def of(reel: dict) -> str:
    """Which lines a recording reads."""
    return hashlib.sha256("\n".join(s["say"] for s in reel["shots"]).encode()).hexdigest()[:12]


def stale(reel: dict) -> bool:
    v = reel.get("voice") or {}
    return v.get("by") == "take" and v.get("of") != of(reel)


def default(cfg: dict) -> dict | None:
    """The narrator of a reel nobody chose one for, or None: then it isn't read aloud."""
    from . import naturalvoice as nv, speech
    c = speech.conf(cfg)
    if c["engine"] not in ("", "browser", None):
        v = speech.lead_voice(cfg)
        return {"by": c["engine"], "voice": v, "name": (nv.VOICES.get(v) or {}).get("called") or v or "The voice in Settings"}
    if nv.ready():
        v = nv.pick_for(c.get("language") or "")
        return {"by": "natural", "voice": v, "name": nv.VOICES[v]["called"]}
    if speech.system_tool()[0] == "say":
        return {"by": "system", "voice": "", "name": "This Mac"}
    return None


def narrator(cfg: dict, reel: dict) -> dict | None:
    v = reel.get("voice") or {}
    return None if v.get("by") == "off" else v or default(cfg)


def choices(cfg: dict) -> list[dict]:
    """The engines a narrator can come from: [{by, name, ok, why, paid, component}], the ones that can speak here first."""
    from . import naturalvoice as nv, speech
    st = speech.status(cfg)["engines"]
    out = [{"by": "natural", "name": "Natural", "ok": nv.ready(), "why": "" if nv.ready() else f"{len(nv.VOICES)} voices that sound like people, in {len(nv.ACCENTS)} accents and languages. Free, and they speak on this computer.",
            "paid": False, "component": "" if nv.ready() else "natural-voice"}]
    out.append({"by": "system", "name": "This computer", "ok": st["system"]["ok"], "why": st["system"]["why"], "paid": False, "component": ""})
    for e in PAID:
        out.append({"by": e, "name": speech.TITLES[e], "ok": st[e]["ok"], "why": st[e]["why"], "paid": True, "component": ""})
    return out


async def find(cfg: dict, said: str) -> dict:
    """The narrator somebody asked for in words: a voice by its name, a kind of voice ("a British woman"), an engine, or nobody.
    ValueError in words, with what there is, when nothing here matches."""
    import re

    from . import naturalvoice as nv, speech
    q = " ".join(str(said or "").lower().replace("’", "'").split())
    W = set(re.findall(r"[\w'-]+", q))
    if q in ("off", "none", "no", "nobody", "silent") or W & {"no", "without"}:
        return {"by": "off"}
    can = [c for c in choices(cfg) if c["ok"]]
    if nv.ready():
        V = list(nv.VOICES.values())
        who = "woman" if W & {"woman", "female", "girl", "lady", "her"} else "man" if W & {"man", "male", "guy", "his"} else ""
        tongue = next((a for a in nv.ACCENTS if a.lower() in W or {"British": "english"}.get(a, "") in W and "uk" in W), "") or ("British" if W & {"uk", "england", "london"} else "American" if W & {"us", "usa", "america"} else "Hindi" if W & {"india", "indian"} else "")
        named = [v for v in V if v["called"].lower() in W or v["id"] == q]
        kind = [v for v in named or V if (not who or v["who"] == who) and (not tongue or v["accent"] == tongue)]
        if named or who or tongue:
            v = (kind or named or V)[0]
            return {"by": "natural", "voice": v["id"], "name": v["called"]}
    for c in can:
        if c["by"] == "natural":
            continue
        try:
            L = await speech.voices(cfg, c["by"])
        except Exception:                                             # noqa: BLE001 - an engine that can't list them isn't searched
            continue
        got = next((v for v in L if v["name"].lower() == q or v["id"].lower() == q), None) or next((v for v in L if v["name"].split(" ")[0].lower() in W), None)
        if got:
            return {"by": c["by"], "voice": got["id"], "name": got["name"]}
    eng = next((c for c in can if c["name"].lower() in q or c["by"] in W), None)
    if eng:
        return {"by": eng["by"], "voice": nv.pick_for("") if eng["by"] == "natural" else "", "name": eng["name"]}
    if W & {"on", "yes", "any", "narrator", "voice"} and default(cfg):
        return default(cfg)
    if not can:
        raise ValueError(f"nothing here can read aloud yet. {len(nv.VOICES)} natural voices are free: Settings → System → Components → Natural voices, or the Narrator card in Stage → Reels")
    raise ValueError(f"there is no voice called '{said}'. " + ("Some of them: " + ", ".join(v["called"] for v in list(nv.VOICES.values())[:8]) + "; or say a British man, a Hindi woman…" if nv.ready() else "See Stage → Reels → Narrator for the ones here"))


async def lines(cfg: dict, reel: dict, log=None, tell=None) -> list | None:
    """Every line read aloud, in order (b'' where a line has no voice), or None when nobody reads it. RuntimeError in words when
    somebody should and not one line came out: a film without the voice that was chosen is not what was asked for."""
    from . import speech
    who, out, why = narrator(cfg, reel), [], ""
    if who and who["by"] == "take":
        who = None
    for i, s in enumerate(reel["shots"]):
        v = s.get("voice") or who
        if not v or v["by"] == "off":
            out.append(b"")
            continue
        try:
            audio, _mime, _i = await speech.speak(cfg, s["say"], agent=cfg.get("agent_name") or "", lead=True, engine=v["by"], voice=v.get("voice") or None)
            out.append(audio)
        except Exception as e:                                        # noqa: BLE001 - said below when it was all of them
            why = str(e)
            out.append(b"")
            if log:
                log(f"a reel's line without a voice: {why}")
        if tell:
            await tell((i + 1) / len(reel["shots"]))
    if why and not any(out):
        raise RuntimeError(f"The narrator couldn't read it: {why.rstrip('.')}. Pick another voice, or switch the narrator off.")
    return out if any(out) else None
