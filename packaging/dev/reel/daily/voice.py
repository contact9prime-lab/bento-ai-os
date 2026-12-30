"""The narrator. Every film's lines are here with where they fall, so the words on screen and the voice are one list.

    uv venv -p 3.12 V && uv pip install -p V/bin/python kokoro-onnx soundfile
    (kokoro-v1.0.onnx and voices-v1.0.bin: github.com/thewh1teagle/kokoro-onnx, release model-files-v1.0)
    V/bin/python packaging/dev/reel/daily/voice.py OUT/voice bored --model FOLDER

Kokoro is an openly licensed voice (Apache-2.0) that runs on this computer: no account, no credits.

It read "A.I." as one word and "lives" with the wrong vowel, and sounded robotic. Supertonic is the other narrator:

    uv pip install -p V/bin/python sherpa-onnx soundfile
    (sherpa-onnx-supertonic-3-tts-int8-2026-05-11: github.com/k2-fsa/sherpa-onnx, release tts-models)
    V/bin/python packaging/dev/reel/daily/voice.py OUT/voice winter --supertonic FOLDER --sid 8 --takes 8

Every take is kept in OUT/voice/takes, because no two are the same. Copy the best one over OUT/voice/<line>.wav.
A recorded or bought narration works too: one mono 16-bit wav per line as OUT/voice/<line>.wav, then winter.py OUT --cut.
The castle film's times below are for such a one (a studio voice, slower than Supertonic). --stills only draws a sheet, it writes no film.
Write AI as "AI", and use another word for one that is spelled alike and said two ways (lives, read, live)."""
import argparse
from pathlib import Path

# line: (shot, seconds into it, what is said, what is shown, how). "|" breaks a row, *word* is the one that matters.
# how: words (they arrive as they are said), whole (there from the first frame), one (a word at a time, large)
LINES = {"bored": {
    "who": ("who", .3, "Guess who the final boss is.", "Guess who the|*final boss* is", "whole"),
    "bored": ("ask", .12, "I got bored. So I built a game, in Bento.", "I got bored.|So I built *a game*|in Bento", "words"),
    "play": ("play", .1, "You play the A.I., and you fly straight through my work.", "You play *the AI*|and fly straight|through my work", "words"),
    "gone": ("play", 3.15, "Meetings. Invoices. Spam. Gone.", "Meetings. Invoices. Spam. *Gone.*", "one"),
    "then": ("boss", .2, "And then, you meet the final boss.", "And then you meet|the *final boss*", "words"),
    "me": ("boss", 3.45, "It's me.", "*It's me.*", "one-line"),
    "no": ("boss", 4.85, "And my only attack... is saying no.", "My only attack|is saying *no*", "words"),
    "win": ("boss", 7.35, "The only way to win? Get me to say yes.", "The only way to win?|Get me to say *yes*", "words"),
    "bento": ("end", .25, "That's Bento. It does the work, and it asks before it acts.", "That's *Bento*.|It does the work and|asks before it acts", "words"),
    "next": ("end", 3.75, "Next time: I give it a goal, and go to sleep.", "Next time: I give it|a goal and *go to sleep*", "words")},
  "berry": {
    "berry": ("a", 0, "A banana is a berry.", "", ""),
    "friend": ("b", 0, "My friend said: no, it isn't.", "My friend said:|*no, it isn't*", "words"),
    "argue": ("c", 0, "I didn't argue. I asked Bento for a reel.", "I didn't argue.|I asked Bento|for *a reel*", "words"),
    "made": ("d", 0, "It wrote it, drew it, and put music on it.", "It wrote it, drew it|and put *music on it*", "words"),
    "send": ("e", 0, "So I hit send.", "So I hit *send*", "words"),
    "straw": ("f", 0, "A strawberry is not.", "", ""),
    "inside": ("f", 0, "A real berry grows its seeds inside.", "", ""),
    "outside": ("f", 0, "A strawberry wears them outside.", "", ""),
    "avocado": ("f", 0, "An avocado is a berry too.", "", ""),
    "lemon": ("f", 0, "And so is a lemon.", "", ""),
    "win": ("g", 0, "Two minutes later. Okay. You win.", "Two minutes later|*Okay, you win*", "words"),
    "bento": ("h", 0, "That's Bento. Win your next argument.", "That's *Bento*.|Win your next argument", "words"),
    "rasp": ("i", 0, "Oh, and a raspberry? Not a berry.", "", "")},
  "maker": {
    "seven": ("hook", 0, "September means seven.", "", ""),
    "nine": ("hook", 0, "So why is it month nine?", "", ""),
    "asked": ("ask", 0, "No idea. So I asked Bento to make me a reel.", "No idea.|So I asked Bento to|*make me a reel*", "words"),
    "wrote": ("made", 0, "It wrote every line.", "It wrote|*every line*", "words"),
    "props": ("made", 0, "It picked the props.", "It picked|*the props*", "words"),
    "beat": ("made", 0, "It cut it to the beat.", "It cut it|*to the beat*", "words"),
    "looks": ("looks", 0, "Then it asked which look I want. There are nine.", "Which look?|There are *nine*", "words"),
    "tap": ("film", 0, "One tap, and it's a real video.", "One tap, and it's|a *real video*", "words"),
    "right": ("film", 0, "Oh, right. The answer.", "Oh, right.|*The answer.*", "words"),
    "march": ("answer", 0, "Rome's first calendar began in March.", "", ""),
    "count": ("answer", 0, "Count from there, and September is seven.", "", ""),
    "january": ("answer", 0, "Then January moved to the front.", "", ""),
    "never": ("answer", 0, "The names never did.", "", ""),
    "bento": ("end", 0, "That's Bento. It runs on your own computer.", "That's *Bento*.|It runs on|your own computer", "words"),
    "eight": ("end", 0, "Oh, and October means eight.", "", "")},
  "winter": {
    "hook": ("lake", .3, "I got a letter from this castle.", "I got a *letter*|from this castle", "whole"),
    "nobody": ("lake", 2.6, "There isn't one human inside.", "There isn't one|*human* inside", "words"),
    "halls": ("halls", -.15, "Every hall is full of AI agents. And they work for me.", "Every hall is full|of *AI agents*|and they work for me", "words"),
    "wish": ("wish", .2, "I gave them one wish: sell every gift box by New Year.", "I gave them *one wish*:|sell every gift box|by *New Year*", "words"),
    "found": ("plan", .5, "They found everyone who bought last year.", "They found everyone|who bought *last year*", "words"),
    "wrote": ("plan", 2.95, "They wrote eighty-six letters.", "They wrote|*86 letters*", "words"),
    "then": ("letter", .2, "And then, they wrote one to me.", "And then they wrote|one *to me*", "words"),
    "may": ("letter", 2.4, "May we send them?", "*May we send them?*", "words"),
    "can": ("ask", -.35, "They can do almost anything. But nothing leaves here without my yes.", "They can do|almost anything.|But nothing leaves|*without my yes*", "words"),
    "yes": ("fly", .1, "Yes.", "*Yes.*", "one"),
    "magic": ("end", .1, "It isn't magic. It's Bento.", "It isn't magic.|It's *Bento*.", "words"),
    "next": ("end", 2.7, "So... what would you wish for?", "What would|*you* wish for?", "words")}}


def supertonic(folder, sid):
    import sherpa_onnx as so
    f = {k: str(folder / v) for k, v in {
        "duration_predictor": "duration_predictor.int8.onnx", "text_encoder": "text_encoder.int8.onnx",
        "vector_estimator": "vector_estimator.int8.onnx", "vocoder": "vocoder.int8.onnx", "tts_json": "tts.json",
        "unicode_indexer": "unicode_indexer.bin", "voice_style": "voice.bin"}.items()}
    model = so.OfflineTtsModelConfig(supertonic=so.OfflineTtsSupertonicModelConfig(**f), num_threads=4)
    tts = so.OfflineTts(so.OfflineTtsConfig(model=model))

    def say(text, speed):
        g = so.GenerationConfig()
        g.sid, g.speed, g.num_steps, g.extra = sid, speed, 16, {"lang": "en"}
        a = tts.generate(text, g)
        return a.samples, a.sample_rate
    return say


def kokoro(folder, voice, lang):
    from kokoro_onnx import Kokoro
    k = Kokoro(str(folder / "kokoro-v1.0.onnx"), str(folder / "voices-v1.0.bin"))
    return lambda text, speed: k.create(text, voice=voice, speed=speed, lang=lang)


def main():
    import numpy as np
    import soundfile as sf
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("film")
    ap.add_argument("--model", type=Path, help="Kokoro's folder")
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--lang", default="en-us")
    ap.add_argument("--supertonic", type=Path, help="Supertonic's folder")
    ap.add_argument("--sid", type=int, default=8)
    ap.add_argument("--takes", type=int, default=1)
    ap.add_argument("--speed", type=float)
    a = ap.parse_args()
    if not (a.model or a.supertonic):
        ap.error("give --supertonic FOLDER or --model FOLDER")
    say = supertonic(a.supertonic, a.sid) if a.supertonic else kokoro(a.model, a.voice, a.lang)
    speed = a.speed or (1. if a.supertonic else 1.1)
    (a.out / "takes").mkdir(parents=True, exist_ok=True)
    for name, (_, _, said, *_) in LINES[a.film].items():
        for n in range(a.takes):
            x, rate = say(said, speed)
            x = np.asarray(x, dtype=np.float32)
            loud = np.flatnonzero(np.abs(x) > .012)
            x = x[max(0, loud[0] - rate // 50):loud[-1] + rate // 14]
            for path in [a.out / "takes" / f"{name}-{n}.wav"] + [a.out / f"{name}.wav"] * (n == 0):
                sf.write(path, x, rate, subtype="PCM_16")
            print(name, n, round(len(x) / rate, 2))


if __name__ == "__main__":
    main()
