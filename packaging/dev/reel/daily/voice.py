"""The narrator. Every film's lines are here with where they fall, so the words on screen and the voice are one list.

    uv venv -p 3.12 V && uv pip install -p V/bin/python kokoro-onnx soundfile
    (kokoro-v1.0.onnx and voices-v1.0.bin: github.com/thewh1teagle/kokoro-onnx, release model-files-v1.0)
    V/bin/python packaging/dev/reel/daily/voice.py OUT/voice bored --model FOLDER

Kokoro is an openly licensed voice (Apache-2.0) that runs on this computer: no account, no credits."""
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
  "winter": {
    "hook": ("lake", .3, "I got a letter from this castle.", "I got a *letter*|from this castle", "whole"),
    "nobody": ("lake", 2.6, "Nobody human lives here.", "Nobody *human*|lives here", "words"),
    "halls": ("halls", .1, "Every hall is full of A.I. agents. And they work for me.", "Every hall is full|of *AI agents*|and they work for me", "words"),
    "wish": ("wish", .1, "I gave them one wish. Sell every gift box by New Year.", "I gave them *one wish*:|sell every gift box|by *New Year*", "words"),
    "found": ("plan", .1, "They found everyone who bought last year.", "They found everyone|who bought *last year*", "words"),
    "wrote": ("plan", 2.7, "They wrote eighty-six letters.", "They wrote|*86 letters*", "words"),
    "then": ("letter", .1, "And then, they wrote one to me.", "And then they wrote|one *to me*", "words"),
    "may": ("letter", 2.2, "May we send them?", "*May we send them?*", "words"),
    "can": ("ask", .1, "They can do almost anything. But nothing leaves here, without my yes.", "They can do|almost anything.|But nothing leaves|*without my yes*", "words"),
    "yes": ("fly", .1, "Yes.", "*Yes.*", "one"),
    "magic": ("end", .1, "It isn't magic. It's Bento.", "It isn't magic.|It's *Bento*.", "words"),
    "next": ("end", 2.7, "So, what would you wish for?", "What would|*you* wish for?", "words")}}


def main():
    import numpy as np
    import soundfile as sf
    from kokoro_onnx import Kokoro
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("film")
    ap.add_argument("--model", type=Path, required=True)
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--lang", default="en-us")
    ap.add_argument("--speed", type=float, default=1.1)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    k = Kokoro(str(a.model / "kokoro-v1.0.onnx"), str(a.model / "voices-v1.0.bin"))
    for name, (_, _, said, *_) in LINES[a.film].items():
        x, rate = k.create(said, voice=a.voice, speed=a.speed, lang=a.lang)
        loud = np.flatnonzero(np.abs(x) > .012)
        x = x[max(0, loud[0] - 500):loud[-1] + 1800]
        sf.write(a.out / f"{name}.wav", x, rate, subtype="PCM_16")
        print(name, round(len(x) / rate, 2))


if __name__ == "__main__":
    main()
