"""Speaks one line at a time for naturalvoice.py, in a process of its own: a request a line on its input, an answer a line on its
output. It imports nothing of Bento and reads nothing but the voice's own folder."""
import array
import json
import os
import sys
import wave

base, model = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.join(base, "lib"))
import sherpa_onnx  # noqa: E402

at = os.path.join(base, model)
one = {"lang": "", "tts": None}


def speaker(lang):
    """One language is open at a time: each takes the whole model again."""
    if one["lang"] != lang:
        one.update(lang="", tts=None)
        f = lambda n: os.path.join(at, n)                             # noqa: E731
        k = sherpa_onnx.OfflineTtsKokoroModelConfig(model=f("model.onnx"), voices=f("voices.bin"), tokens=f("tokens.txt"), data_dir=f("espeak-ng-data"), lang=lang)
        c = sherpa_onnx.OfflineTtsConfig(model=sherpa_onnx.OfflineTtsModelConfig(kokoro=k, num_threads=max(1, min(4, os.cpu_count() or 1)), provider="cpu"))
        one.update(lang=lang, tts=sherpa_onnx.OfflineTts(c))
    return one["tts"]


for line in sys.stdin:
    try:
        r = json.loads(line)
        a = speaker(r["lang"]).generate(r["text"], sid=int(r["sid"]), speed=1.0)
        if not a.samples:
            raise ValueError("there was nothing in it to read")
        pcm = array.array("h", (int(max(-1.0, min(1.0, x)) * 32767) for x in a.samples))
        if sys.byteorder == "big":
            pcm.byteswap()
        with wave.open(r["out"], "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(a.sample_rate)
            w.writeframes(pcm.tobytes())
        said = {"ok": True}
    except Exception as e:                                            # noqa: BLE001 - said in words
        said = {"ok": False, "why": str(e)[:200]}
    print(json.dumps(said), flush=True)
