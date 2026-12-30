"""Voices that sound like people, spoken on this computer: free, offline, and no key.

Asked for as "it doesn't have an option to have speaker narration" and "it should have different voices". The voices a computer
comes with are either a Mac's own or espeak's, which nobody would put on a reel, and the natural ones cost money per word. This is
Kokoro (an 82-million-parameter open model, Apache-2.0) run by sherpa-onnx, and it brings 38 voices in seven languages.

  * **Asked for, never shipped.** The model is 350 MB, and the library carries espeak-ng's pronunciation rules (GPL-3.0). It goes
    into a folder of its own in the person's home when they say yes (components.py `natural-voice`), never into Bento's environment.
  * **It speaks in a process of its own** (naturalvoice_worker.py), started at the first line and ended when nobody has asked for
    `IDLE_S`: the model takes about 500 MB while it is open, and voiceprint.py uses another version of the same library.
  * **The words go in on its input as data**, never as an argument.
  * sherpa-onnx is kept below 2.0, which dropped the pronunciation rules: names and new words came out as silence.

Measured on four cores with no graphics card: ready in 1 s, then three times faster than it speaks (4 s of speech in 1.4 s).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

MODEL = "kokoro-multi-lang-v1_0"
MODEL_URL = f"https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/{MODEL}.tar.bz2"
MODEL_SHA = "554078e536e7f426be00f3bda601307dbc26b3baa3607af962abe61fe167c25c"
IDLE_S = 90
LINE_S = 120
#: what its files are called, so half a download is never "ready"
FILES = ("model.onnx", "voices.bin", "tokens.txt", "espeak-ng-data")

#: accent -> (language tag, the pronunciation it is read with)
ACCENTS = {"American": ("en-US", "en-us"), "British": ("en-GB", "en-gb-x-rp"), "Hindi": ("hi-IN", "hi"), "Spanish": ("es-ES", "es"), "French": ("fr-FR", "fr"), "Italian": ("it-IT", "it"),
           "Portuguese": ("pt-BR", "pt-br")}
#: the voices, the best of each kind first (the makers' own grades), with the number the model knows each by
_V = (("American", "woman", "heart:3 bella:2 nicole:6 aoede:1 kore:5 sarah:9 alloy:0 nova:7 sky:10 jessica:4 river:8", "af"),
      ("American", "man", "michael:16 fenrir:14 puck:18 echo:12 eric:13 liam:15 onyx:17 adam:11", "am"),
      ("British", "woman", "emma:21 isabella:22 alice:20 lily:23", "bf"), ("British", "man", "george:26 fable:25 lewis:27 daniel:24", "bm"),
      ("Hindi", "woman", "alpha:31 beta:32", "hf"), ("Hindi", "man", "omega:33 psi:34", "hm"), ("Spanish", "woman", "dora:28", "ef"), ("Spanish", "man", "alex:29", "em"),
      ("French", "woman", "siwis:30", "ff"), ("Italian", "woman", "sara:35", "if"), ("Italian", "man", "nicola:36", "im"), ("Portuguese", "woman", "dora:42", "pf"), ("Portuguese", "man", "alex:43", "pm"))


def _table() -> dict[str, dict]:
    out = {}
    for accent, who, names, pre in _V:
        for n in names.split():
            name, sid = n.split(":")
            out[f"{pre}_{name}"] = {"id": f"{pre}_{name}", "sid": int(sid), "called": name.capitalize(), "accent": accent, "who": who, "lang": ACCENTS[accent][0]}
    return out


VOICES = _table()


def base() -> Path:
    return Path(os.environ.get("AGENTOS_NATURAL_VOICE_DIR") or Path.home() / ".local/share/bento/natural-voice")


def ready() -> bool:
    at = base()
    return (at / "lib/sherpa_onnx").exists() and all((at / MODEL / f).exists() for f in FILES)


def voices() -> list[dict]:
    """Every voice, in the words a list shows: name, and what it is."""
    return [{"id": v["id"], "name": f"{v['called']} ({v['accent']} {v['who']})", "called": v["called"], "accent": v["accent"], "who": v["who"], "lang": v["lang"]} for v in VOICES.values()]


def pick_for(language: str) -> str:
    """The voice to start with for somebody's language."""
    want = (language or "en-US").lower()
    for test in (lambda v: v["lang"].lower() == want, lambda v: v["lang"].lower().split("-")[0] == want.split("-")[0]):
        got = next((k for k, v in VOICES.items() if test(v)), "")
        if got:
            return got
    return "af_heart"


# ---- the process that speaks ----

_LOCK = threading.Lock()
_AT: dict = {"proc": None, "used": 0.0, "dir": ""}


def _start() -> subprocess.Popen:
    from .slm import ENV_KEEP
    p = _AT["proc"]
    if p and p.poll() is None and _AT["dir"] == str(base()):
        return p
    _end()
    env = {k: os.environ[k] for k in ENV_KEEP if k in os.environ}
    p = subprocess.Popen([sys.executable, "-I", "-u", str(Path(__file__).with_name("naturalvoice_worker.py")), str(base()), MODEL], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, env=env, text=True, encoding="utf-8", start_new_session=True)
    _AT.update(proc=p, dir=str(base()))
    threading.Thread(target=_watch, args=(p,), daemon=True, name="natural-voice").start()
    return p


def _watch(p: subprocess.Popen) -> None:
    """End it when nobody has asked for a while."""
    while p.poll() is None:
        time.sleep(min(5.0, IDLE_S / 4))
        with _LOCK:
            if p is _AT["proc"] and time.monotonic() - _AT["used"] > IDLE_S:
                _end()
                return


def _end() -> None:
    p, _AT["proc"] = _AT["proc"], None
    if p:
        try:
            p.stdin.close()
            p.wait(1)
        except Exception:                                             # noqa: BLE001 - it is being ended either way
            p.kill()
            p.wait()


def stop() -> None:
    with _LOCK:
        _end()


_KINGS = ("Alexander|Alfonso|Bahadur Shah|Benedict|Catherine|Charles|Christian|Constantine|Cyrus|Darius|Edward|Elizabeth|Ferdinand|Francis|Frederick|George|Gregory|Gustav|Haakon|Harald|Henry|Innocent|Ivan|"
          "James|John|John Paul|Juliana|Karl|Leo|Leopold|Louis|Margrethe|Mary|Mehmed|Murad|Napoleon|Nicholas|Olav|Paul|Peter|Philip|Pius|Ramesses|Ramses|Rama|Richard|Rudolf|Selim|Shah Alam|Umberto|Urban|Victor Emmanuel|Wilhelm|William|Xerxes")
_KING = re.compile(rf"\b({_KINGS}) ([IVX]{{1,5}})\b(?!['’]|\.[A-Z]| (?:think|thought|know|knew|am|have|will|would|love|like|want)\b)")
_ROMAN = re.compile(r"\b([A-Z][a-z]+) (II|III|IV|VI|VII|VIII|IX|XI|XII|XIII|XIV|XV|XVI)\b(?!\.[A-Z])")


def _count(r: str) -> int:
    v = {"I": 1, "V": 5, "X": 10}
    return sum(-v[a] if v[a] < v.get(b, 0) else v[a] for a, b in zip(r, r[1:] + " "))


def aloud(text: str) -> str:
    """The words as a person would say them: the voice reads "Charles II" as "Charles roman two" by itself."""
    nth = lambda n: f"{n}{'th' if 10 < n < 14 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"      # noqa: E731
    text = _KING.sub(lambda m: f"{m[1]} the {nth(_count(m[2]))}", text)
    return _ROMAN.sub(lambda m: f"{m[1]} {_count(m[2])}", text)


def speak(text: str, voice: str) -> bytes:
    """One line as a WAV. RuntimeError in words when it can't be said."""
    v = VOICES.get(voice)
    if not v:
        raise RuntimeError("There is no natural voice by that name.")
    if not ready():
        raise RuntimeError("The natural voices aren't on this computer yet.")
    with _LOCK, tempfile.TemporaryDirectory(prefix="bento-voice-") as d:
        out = Path(d) / "line.wav"
        p = _start()
        _AT["used"] = time.monotonic()
        late = threading.Timer(LINE_S, p.kill)                        # a line that never comes back never holds the next one
        late.start()
        try:
            p.stdin.write(json.dumps({"sid": v["sid"], "lang": ACCENTS[v["accent"]][1], "text": aloud(text) if ACCENTS[v["accent"]][1].startswith("en") else text, "out": str(out)}) + "\n")
            p.stdin.flush()
            said = json.loads(p.stdout.readline() or "{}")
        except (OSError, ValueError):
            said = {}
        finally:
            late.cancel()
            _AT["used"] = time.monotonic()
        if not said.get("ok") or not out.is_file():
            if not said:
                _end()
            raise RuntimeError(f"{v['called']} couldn't say it: {said.get('why') or 'the voice stopped'}")
        return out.read_bytes()
