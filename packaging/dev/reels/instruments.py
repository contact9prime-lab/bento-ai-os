"""The instruments a reel is scored with: real recordings, cut into single notes and put into one file.

    python packaging/dev/reels/instruments.py --font MuseScore_General_Full.sf3 --hits sonic-pi/samples [--work DIR]

Notes are played out of MuseScore_General (MIT, parts CC0 and public domain) with fluidsynth; drums and effects are Sonic Pi's
CC0 recordings (the few that aren't CC0 are not named here) and MuseScore_General's percussion. Both come as Debian packages:
musescore-general-soundfont and sonic-pi-samples. Writes agentos/ui/assets/reel/band.mp3 and band.json: for every sound the
second it starts at, how long it is, and the note it was played at. The file opens with a click, because an MP3 decoder adds a
little silence of its own and each adds a different amount: the page finds the click and measures from there."""
import argparse
import json
import struct
import subprocess
import wave
from array import array
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "agentos/ui/assets/reel"
SR = 44100
# name: (bank, program, notes, seconds a note rings, velocity)
NOTES = {
    "piano": (0, 0, (36, 43, 50, 57, 64, 71, 78), 2.6, 92), "keys": (0, 4, (40, 47, 54, 61, 68, 75), 2.4, 96),
    "guitar": (0, 25, (40, 46, 52, 58, 64, 70), 2.2, 96), "nylon": (0, 24, (43, 50, 57, 64, 71), 2.0, 96),
    "funk": (8, 28, (45, 52, 59, 66), .7, 112), "bass": (0, 33, (28, 34, 40, 46), 1.5, 108), "upright": (0, 32, (28, 34, 40, 46), 1.4, 110),
    "deep": (0, 38, (28, 36, 44), 1.4, 110), "strings": (0, 49, (43, 50, 57, 64, 71, 78), 3.4, 92), "pizz": (0, 45, (48, 55, 62, 69, 76), .8, 110),
    "marimba": (0, 12, (48, 55, 62, 69, 76), .9, 104), "bells": (0, 9, (72, 79, 86), 1.5, 88), "kalimba": (0, 108, (55, 62, 69, 76), 1.2, 100),
    "choir": (0, 52, (48, 55, 62, 69), 3.2, 90), "brass": (0, 61, (46, 53, 60, 67), 1.6, 108), "flute": (0, 73, (62, 69, 76), 1.7, 96),
}
KIT = {"clap": 39, "rim": 37, "shaker": 82, "tamb": 54, "crash": 49, "ride": 51}          # out of the percussion bank, by its key
DRUM = {"taiko": (0, 116, 45, 1.6), "timpani": (0, 47, 41, 2.0), "reverse": (0, 119, 60, 1.6)}
HITS = {"kick": ("bd_haus", .5), "kick_fat": ("bd_fat", .4), "kick_soft": ("drum_bass_soft", .6), "kick_heavy": ("drum_heavy_kick", .5), "sub": ("bd_808", 1.4),
        "snare": ("sn_dolf", .5), "snare_soft": ("drum_snare_soft", .4), "snare_hard": ("drum_snare_hard", .5), "snare_dub": ("sn_dub", .6), "snap": ("perc_snap", .3),
        "hat": ("drum_cymbal_closed", .25), "hat_open": ("drum_cymbal_open", .7), "tom_lo": ("drum_tom_lo_hard", .7), "tom_mid": ("drum_tom_mid_hard", .7), "tom_hi": ("drum_tom_hi_hard", .6),
        "splash": ("drum_splash_soft", 1.3), "boom": ("misc_cineboom", 3.4), "swoosh": ("ambi_swoosh", 1.2), "dark": ("ambi_dark_woosh", 2.2), "tick": ("elec_tick", .12), "pop": ("elec_pop", .2),
        "blip": ("elec_blip2", .3), "ping": ("elec_ping", .6), "wood": ("elec_wood", .3), "chime": ("elec_chime", 1.6), "till": ("perc_till", 1.6), "scratch": ("vinyl_scratch", .4), "hiss": ("vinyl_hiss", 5.0)}


def var(n: int) -> bytes:
    out = [n & 127]
    while n := n >> 7:
        out.insert(0, n & 127 | 128)
    return bytes(out)


def played(work: Path, font: Path, name: str, bank: int, prog: int, notes, ring: float, vel: int, chan: int = 0) -> list[array]:
    """Each note on its own, rung for `ring` seconds with a gap after it, cut out of one recording."""
    tick, step = 960, ring + 1.4                                      # one second is 960 ticks at 60 beats a minute
    ev = b"\x00\xff\x51\x03\x0f\x42\x40" + (bytes([0, 0xB0 | chan, 0, bank]) if chan != 9 else b"") + bytes([0, 0xC0 | chan, prog]) + bytes([0, 0xB0 | chan, 91, 0, 0, 0xB0 | chan, 93, 0])
    for i, n in enumerate(notes):
        ev += var(int(tick * (.5 if not i else step - ring))) + bytes([0x90 | chan, n, vel]) + var(int(tick * ring)) + bytes([0x80 | chan, n, 0])
    ev += var(tick * 2) + b"\xff\x2f\x00"
    mid, wav = work / f"{name}.mid", work / f"{name}.wav"
    mid.write_bytes(b"MThd" + struct.pack(">IHHH", 6, 0, 1, tick) + b"MTrk" + struct.pack(">I", len(ev)) + ev)
    subprocess.run(["fluidsynth", "-ni", "-q", "-R", "0", "-C", "0", "-g", "0.7", "-r", str(SR), "-F", str(wav), str(font), str(mid)], check=True, capture_output=True)
    a = mono(wav)
    return [a[int((.5 + i * step) * SR):int((.5 + i * step + ring + .25) * SR)] for i in range(len(notes))]


def mono(path: Path) -> array:
    if path.suffix != ".wav" or wave.open(str(path)).getframerate() != SR:
        w = path.with_suffix(".44.wav") if path.suffix == ".wav" else Path(str(path) + ".wav")
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-ac", "1", "-ar", str(SR), str(w)], check=True)
        path = w
    with wave.open(str(path)) as f:
        a, ch = array("h", f.readframes(f.getnframes())), f.getnchannels()
    return a if ch == 1 else array("h", [(a[i] + a[i + 1]) // 2 for i in range(0, len(a) - 1, 2)])


def tidy(a: array, secs: float, level: float = .82) -> array:
    """From where it starts, to a short fade at its end, as loud as the rest."""
    top = max((abs(x) for x in a), default=1) or 1
    at = next((i for i, x in enumerate(a) if abs(x) > top * .02), 0)
    a = a[max(0, at - 40):][:int(secs * SR)]
    k, fade = 32767 * level / top, min(len(a), int(SR * .09))
    return array("h", [int(x * k * min(1, (len(a) - i) / fade)) for i, x in enumerate(a)])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--font", type=Path, required=True)
    p.add_argument("--hits", type=Path, required=True)
    p.add_argument("--work", type=Path, default=Path("/tmp/band"))
    o = p.parse_args()
    o.work.mkdir(parents=True, exist_ok=True)
    got: list[tuple[str, int, array]] = []
    for name, (bank, prog, notes, ring, vel) in NOTES.items():
        got += [(name, n, tidy(a, ring + .2)) for n, a in zip(notes, played(o.work, o.font, name, bank, prog, notes, ring, vel))]
    for name, a in zip(KIT, played(o.work, o.font, "kit", 0, 0, tuple(KIT.values()), 1.4, 112, chan=9)):
        got.append((name, 0, tidy(a, 1.6 if name in ("crash", "ride") else .35)))
    for name, (bank, prog, n, ring) in DRUM.items():
        got.append((name, 0, tidy(played(o.work, o.font, name, bank, prog, (n,), ring, 118)[0], ring)))
    for name, (f, secs) in HITS.items():
        import shutil
        src = o.work / f"{f}.flac"
        shutil.copyfile(next(o.hits.rglob(f"{f}.flac")), src)
        got.append((name, 0, tidy(mono(src), secs)))
    gap, out, book = array("h", bytes(2 * int(SR * .05))), array("h", bytes(2 * int(SR * .1))), {}
    out.extend([30000, -30000] * 12)                                  # the click everything is measured from
    zero = int(SR * .1)
    out.extend(gap * 3)
    for name, note, a in got:
        book.setdefault(name, []).append([note, round((len(out) - zero) / SR, 5), round(len(a) / SR, 4)])
        out.extend(a)
        out.extend(gap)
    raw = o.work / "band.wav"
    with wave.open(str(raw), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(out.tobytes())
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-c:a", "libmp3lame", "-b:a", "96k", "-map_metadata", "-1", str(OUT / "band.mp3")], check=True)
    (OUT / "band.json").write_text(json.dumps(book, separators=(",", ":")) + "\n", encoding="utf-8")
    print(len(got), "sounds,", round(len(out) / SR), "s,", (OUT / "band.mp3").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
