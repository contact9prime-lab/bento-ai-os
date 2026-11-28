"""Hot corners fire once per arrival, quickly, and never when the pointer only passes.

Reported as "the hot corners are really really weird. very slow". Measured in Chromium at
1440x900 on master: resting in a corner with a trackpad's jitter fired it 30 to 32 times in
two seconds (it re-armed after every firing, so Overview and the Control Centre flickered
open and shut), a pointer flying into the top-left corner and off the page towards the tab
strip still fired, the dwell was 240 ms, and the wall faded in over 180 ms after that.

The trigger is run here in Node with a fake clock, a fake frame and the real file.
"""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

JS = Path(__file__).resolve().parents[1] / "agentos" / "ui" / "src" / "js"
SRC = (JS / "15b-hotcorners.js").read_text()

HARNESS = r"""
const vm = require('vm');
const src = process.argv[1], stored = process.argv[2];
let now = 0, timers = [], frames = [], handlers = {}, docHandlers = {}, writes = 0;
const hint = {style:{setProperty(){}}, classList:{_on:false, add(){this._on=true; writes++}, remove(){this._on=false; writes++},
  contains(){return this._on}}, set className(v){writes++}, get offsetWidth(){return 1}};
const ctx = {
  innerWidth: 1440, innerHeight: 900, console,
  localStorage: {getItem: k => k==='hotcorners' ? stored : null, setItem(){}},
  performance: {now: () => now},
  setTimeout: (fn, ms) => { const t = {fn, at: now + ms}; timers.push(t); return t },
  clearTimeout: t => { timers = timers.filter(x => x !== t) },
  requestAnimationFrame: fn => { frames.push(fn); return frames.length },
  addEventListener: (n, fn) => { (handlers[n] = handlers[n] || []).push(fn) },
  document: {querySelector: () => null, createElement: () => hint, body: {appendChild(){}},
    addEventListener: (n, fn) => { (docHandlers[n] = docHandlers[n] || []).push(fn) }},
  isMobile: () => false,
};
vm.createContext(ctx);
vm.runInContext(src + '\n;globalThis.__delay = () => HOTCORNERS.delay;', ctx);
const fires = [];
ctx.hcFire = c => fires.push([c, now]);
function tick(ms) {           // advance the clock a frame at a time
  const end = now + ms;
  while (now < end) {
    now = Math.min(end, now + 16);
    const f = frames; frames = []; f.forEach(fn => fn(now));
    const due = timers.filter(t => t.at <= now); timers = timers.filter(t => t.at > now); due.forEach(t => t.fn());
  }
}
const move = (x, y, mx = 0, my = 0) => handlers.pointermove.forEach(h => h({clientX: x, clientY: y, movementX: mx, movementY: my, pointerType: 'mouse'}));
const out = {delay: ctx.__delay()};

// 1. arrive, rest with jitter for two seconds: fires once, after the dwell
move(700, 450); tick(100); fires.length = 0;
move(3, 3, -40, -40); const t0 = now;
for (let i = 0; i < 120; i++) { tick(16); move(1 + i % 3, 2 + i % 2, (i % 2) ? 1 : -1, 0) }
out.rest = fires.length; out.restAfter = fires.length ? fires[0][1] - t0 : null;

// 2. leave and come back: fires again
move(700, 450); tick(500); fires.length = 0;
move(2, 2); tick(400); out.again = fires.length;

// 3. arrive and carry on off the page: never fires
move(700, 450); tick(500); fires.length = 0;
move(40, 40); tick(16); move(2, 2); tick(16);
docHandlers.mouseout.forEach(h => h({relatedTarget: null, clientX: -5, clientY: -5}));
tick(600); out.offPage = fires.length;

// 4. fly through the corner without stopping: never fires
move(700, 450); tick(500); fires.length = 0;
move(30, 600); tick(16); move(2, 897); tick(16); move(60, 897); tick(600); out.flyBy = fires.length;

// 5. push into the corner: fires before the dwell is over
move(700, 450); tick(500); fires.length = 0;
move(2, 897, -30, 30); const t1 = now;
for (let i = 0; i < 10 && !fires.length; i++) { tick(16); move(0, 899, -8, 8) }
out.pushAfter = fires.length ? fires[0][1] - t1 : null;

// 6. a click in the corner is a click: it does not fire, and the corner waits for a fresh arrival
move(700, 450); tick(500); fires.length = 0;
move(2, 2); tick(16);
handlers.pointerdown.forEach(h => h({clientX: 2, clientY: 2})); tick(600); move(3, 3); tick(600);
out.click = fires.length;

// 7. moving about the desktop touches nothing on the page, and is handled once a frame
move(700, 450); tick(500); writes = 0; frames = [];
for (let i = 0; i < 50; i++) move(300 + i, 400);
out.framesQueued = frames.length; tick(16);
for (let i = 0; i < 200; i++) { move(300 + i, 400 + i % 50); tick(16) }
out.writes = writes;
console.log(JSON.stringify(out));
"""


def run(stored="{}"):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    p = subprocess.run(["node", "-e", HARNESS, SRC, stored], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_resting_in_a_corner_fires_once_after_a_short_dwell():
    r = run()
    assert r["rest"] == 1, "jitter in the corner must not re-arm it"
    assert 150 <= r["restAfter"] <= 250
    assert r["again"] == 1, "leaving and coming back is a new arrival"


def test_passing_through_or_off_the_page_does_not_fire():
    r = run()
    assert r["offPage"] == 0
    assert r["flyBy"] == 0


def test_pushing_into_the_corner_fires_sooner_and_a_click_does_not_fire():
    r = run()
    assert r["pushAfter"] is not None and r["pushAfter"] < 150
    assert r["click"] == 0


def test_moving_about_costs_one_frame_and_no_page_writes():
    r = run()
    assert r["framesQueued"] == 1, "moves are coalesced into one frame"
    assert r["writes"] == 0, "the hint is touched only when a corner is entered or left"


def test_the_old_slow_default_moves_and_a_chosen_dwell_stays():
    assert run(json.dumps({"delay": 240}))["delay"] == 180
    assert run(json.dumps({"delay": 400}))["delay"] == 400


def test_the_wall_opens_quickly_from_a_corner():
    deck = (JS / "06a-deck.js").read_text()
    assert "function deckFull(on,tab,opt)" in deck and "opt&&opt.quick" in deck
    assert "deckFull(true,tab,{quick:true})" in SRC
