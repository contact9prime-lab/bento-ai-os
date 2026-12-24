"""Daily video: the Town. Off-duty agents go for a walk, work comes in and they run to their desks, and
the one that wants to push something live asks first.

    BENTO_PY=.venv/bin/python python packaging/dev/reel/daily/town.py OUT            # the whole film
    ... town.py OUT --stills 1.0,4.5,12                                              # only these moments

Each shot is a Bento of its own, so they film side by side. Then sound, end card and one mp4."""
import argparse
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from cut import CSS, JS, assemble
from stage import ASK, FPS, Stage

# name, seconds
SHOTS = [("walk", 6.4), ("ask", 2.8), ("run", 5.2), ("yes", 5.8), ("end", 3.2)]
LEN = dict(SHOTS)
ease = lambda q: (lambda q: q * q * (3 - 2 * q))(max(0.0, min(1.0, q)))
mix = lambda a, b, q: tuple(x + (y - x) * q for x, y in zip(a, b))


def camera(s, v):
    s.p.evaluate("([x,z,h])=>{OF3.anim=null;OF3.userMoved=true;of3Frame({x,z,h})}", list(v))


def say(s, html, t, a, b, where="top"):
    """A caption between a and b seconds of the shot; it pops in over five frames."""
    q = 0 if t < a or t >= b else min(1, (t - a) * 6 + .15)
    s.p.evaluate("([h,q,w])=>filmCap(h,q,w)", [html, q, where])


def spot(s, *names):
    """Where these people are walking, as the middle of the picture."""
    ps = s.p.evaluate("ns=>ns.map(n=>OFFICE.people[n].off).filter(Boolean).map(o=>[o.x,o.z])", list(names))
    assert ps, f"nobody of {names} is out walking"
    return sum(p[0] for p in ps) / len(ps), sum(p[1] for p in ps) / len(ps)


def stroll(s, *names, out=0):
    """Let time pass until all of them are on the move this far from their house, and say where that is."""
    s.skip(16)
    for _ in range(400):
        if s.p.evaluate("([ns,far])=>ns.every(n=>{const o=OFFICE.people[n].off;return o&&o.move&&o.to&&Math.hypot(o.to.x-o.x,o.to.z-o.z)>.5&&Math.hypot(o.home.x-o.x,o.home.z-o.z)>=far})",
                        [list(names), out]):
            break
        s.skip(.2)
    return spot(s, *names)


def send(s):
    s.p.evaluate("()=>document.body.classList.add('film-bar')")
    s.p.fill("#omni-in", ASK)
    s.p.press("#omni-in", "Enter")
    s.p.evaluate("()=>document.body.classList.remove('film-bar')")
    s.p.wait_for_function("()=>Object.values(OFFICE.people).filter(p=>p.busy).length>=8", timeout=60000)
    s.p.wait_for_timeout(1500)


def walk(s):
    c = stroll(s, "dana", "finn")
    wide, near = (0, 0, 27), (c[0], c[1], 3.4)

    def at(t):
        camera(s, mix(wide, near, ease((t - 1.3) / 2.1)) if t < 3.4 else (c[0] + (t - 3.4) * .06, c[1] - (t - 3.4) * .06, 3.4 - (t - 3.4) * .1))
        say(s, "My AI agents<br>live in a <em>town</em>", t, -1, 3.0) if t < 3.0 else say(s, "Nothing to do?<br>They go for a walk", t, 3.3, 9)
    return at


def ask(s):
    s.skip(16)
    s.p.evaluate("()=>document.body.classList.add('film-bar')")

    def at(t):
        camera(s, (0, 0, 27 - t * .5))
        n = int(max(0, t - .35) * 19)
        s.p.evaluate("v=>{const i=$('#omni-in');i.value=v;i.focus()}", ASK[:n])
        say(s, "Then I give them work", t, 0, 9)
    return at


def run(s):
    c = stroll(s, "dana", "finn", out=.7)
    send(s)

    def at(t):
        near = mix((c[0] - .3, c[1] - .3, 4), (c[0] - 1.2, c[1] - 1.2, 5.4), ease(t / 1.5))
        camera(s, mix(near, (0, 0, 27), ease((t - 2.1) / 1.5)))
        say(s, "They <em>run</em> to their desks", t, 0, 2.7) if t < 2.7 else say(s, "Eight agents.<br>Eight jobs. At once.", t, 2.8, 9)
        return .4 if t < 1.6 else 1                               # the run is over in a second, so it is shown slower
    return at


def yes(s):
    s.skip(16)
    send(s)
    s.skip(5)
    s.p.evaluate("()=>document.body.classList.add('film-card')")
    s.p.wait_for_selector(".ap-float", timeout=60000)
    home = s.p.evaluate("()=>{const r=OFFICE.L.rooms.find(r=>r.name==='Engineering');return [r.cx/OF3_U,r.cy/OF3_U]}")
    done = []

    def at(t):
        camera(s, (home[0] - 1.9, home[1] - 1.9, 7.4 - t * .12))
        if t >= 3.4 and not done:
            done.append(1)
            s.p.evaluate("()=>filmTap('.ap-float .btns button')")
        if t >= 3.75 and len(done) == 1:
            done.append(1)
            s.p.evaluate("()=>document.querySelector('.ap-float .btns button').click()")
        if t >= 4.0:
            s.p.evaluate("()=>{const d=$('#filmtap');if(d)d.remove()}")
        say(s, "One wants to push it <em>live</em>.<br>It asks first.", t, 0, 3.9) if t < 3.9 else say(s, "It waited for<br>your <em>yes</em>", t, 4.0, 9)
    return at


def film(name, out, stills=None):
    frames = out / name
    frames.mkdir(parents=True, exist_ok=True)
    with Stage(out / f"stage-{name}", CSS, hour=17.2 if name == "yes" else 10) as s:
        s.p.evaluate(JS)
        at = globals()[name](s)
        for i in range(round(LEN[name] * FPS)):
            t = i / FPS
            want = stills is None or any(abs(x - t) < .5 / FPS for x in stills)
            pace = at(t) or 1
            if want:
                s.step(1000 / FPS * pace)
                s.p.evaluate("()=>filmClear()")
                s.shot(frames / f"{i:05d}.jpg")
                print(name, i, flush=True)
            else:
                s.step(1000 / FPS * pace, draw=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out", type=Path)
    ap.add_argument("--shot")
    ap.add_argument("--stills")
    ap.add_argument("--cut", action="store_true", help="only put the filmed frames together")
    a = ap.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    stills = [float(x) for x in a.stills.split(",")] if a.stills else None
    if a.shot:
        return film(a.shot, out, stills)
    if not a.cut:
        jobs, at = [], 0
        for k, (n, secs) in enumerate(SHOTS[:-1]):
            mine = None if stills is None else [round((x - at) * FPS) / FPS for x in stills if at <= x < at + secs]
            at += secs
            if mine == []:
                continue
            cmd = [sys.executable, __file__, str(out), "--shot", n] + (["--stills", ",".join(map(str, mine))] if mine else [])
            jobs.append((n, subprocess.Popen(cmd, env={**os.environ, "FILM_PORT": str(8751 + k)})))
        bad = [n for n, j in jobs if j.wait()]
        if bad:
            sys.exit(f"these shots failed: {bad}")
    if stills is None:
        print(assemble(out, SHOTS, "bento-town", taps=[("yes", 3.4)], pops=[("walk", 0), ("walk", 3.3), ("ask", 0), ("run", 0), ("run", 2.8), ("yes", 0), ("yes", 4.0)],
                       keys=("ask", .35, len(ASK) / 19)))


if __name__ == "__main__":
    main()
