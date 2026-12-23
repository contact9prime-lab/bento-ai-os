"""Pop-ups share one column, make room, and leave when they should (00m-pops.js, toast() in 00-core.js).

Asked for as "look at toasts and pop ups, they overlap or stick around". Four things each placed
themselves in the same corner. The live check, which measures every pair of boxes on a desktop and a
phone, is packaging/dev/popups/run.py; this pins what it found.
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

SRC = Path(__file__).parent.parent / "agentos/ui/src"
JS, CSS = SRC / "js", SRC / "css"
ALL = "\n".join(p.read_text() for p in sorted(CSS.glob("*.css")))


def test_nothing_that_pops_up_places_itself():
    # the column decides; a rule that pins one of them to a corner is how two sat on each other
    for m in re.finditer(r"([^{}]*(?:\.ap-float|#toasts|#aibubble|\.procard)[^{}]*)\{([^}]*)\}", ALL):
        sel, body = m.group(1).strip(), m.group(2)
        if "#pops" in sel or ".pc-" in sel or " ." in sel.split(",")[-1].replace(".approval.ap-float", "").strip()[-12:]:
            continue
        if re.search(r"(?<![-\w])(bottom|right):\s*calc\((var\(--(tbh|chrome-b|deckh)|min\(440px)", body) and "#pops" not in ALL[:m.start()][-200:]:
            assert ".procard" in sel or ".toast" in sel, f"{sel} pins itself to a corner"
    pops = re.search(r"#pops\{([^}]*)\}", ALL).group(1)
    assert "position:fixed" in pops and "var(--pop-b" in pops and "pointer-events:none" in pops
    for js, call in (("09-websocket.js", "popsAdd(box)"), ("09-websocket.js", "popsAdd(b)"), ("24-notifications.js", "popsAdd(c)"), ("00-core.js", "popsAdd(box)")):
        assert call in (JS / js).read_text(), f"{js} puts its pop-up in the column"


def test_one_question_at_a_time_and_it_says_more_come():
    assert "#pops>.ap-float~.ap-float{display:none}" in ALL
    ws = (JS / "09-websocket.js").read_text()
    body = ws[ws.index("function approvalVisible"):ws.index("function approvalFloat")]
    assert "#pops>.ap-float" in body, "one behind the first isn't lost, so the watch doesn't float it again and again"
    assert "more question after this one" in (JS / "00m-pops.js").read_text()


@pytest.mark.skipif(not shutil.which("node"), reason="needs node to run the page's own toast()")
def test_a_toast_folds_leaves_and_waits():
    core = (JS / "00-core.js").read_text()
    code = """
class N{constructor(){this.children=[];this.dataset={};this.style={setProperty(){}};this._l={};this._c=new Set();this.isConnected=true;
  this.classList={add:c=>this._c.add(c),remove:c=>this._c.delete(c),contains:c=>this._c.has(c)}}
 set className(v){this._c=new Set(v.split(' '))} get className(){return [...this._c].join(' ')}
 set innerHTML(v){this._t=new N()} setAttribute(){} addEventListener(){}
 querySelector(s){return s==='.toast-t'?(this._t=this._t||new N()):s==='.toast-n'?this._n:null}
 after(c){this.n=c} appendChild(c){this.children.push(c);c.parent=this} prepend(c){this.children.unshift(c);c.parent=this}
 remove(){this.isConnected=false;if(this.parent)this.parent.children=this.parent.children.filter(x=>x!==this)}}
let box=null;const document={hidden:false,getElementById:()=>box,createElement:()=>{const n=new N();if(!box){box=n}return n},
 body:{appendChild(){}},addEventListener(){},removeEventListener(){}};
let now=0,q=[];const Date={now:()=>now};
const setTimeout=(f,ms)=>{const t={f,at:now+ms};q.push(t);return t},clearTimeout=t=>{q=q.filter(x=>x!==t)};
const setInterval=(f,ms)=>{const t={f,at:now+ms,every:ms};q.push(t);return t},clearInterval=clearTimeout;
const go=ms=>{const end=now+ms;for(;;){const t=q.filter(x=>x.at<=end).sort((a,b)=>a.at-b.at)[0];if(!t)break;now=t.at;if(t.every)t.at+=t.every;else q=q.filter(x=>x!==t);t.f()}now=end};
""" + core[core.index("var TOAST_IC="):core.index("const fmtBytes")] + """
const out={};toast('Saved.');
out.again=(toast('Saved.'),toast('Saved.'),box.children.length);
go(3900);out.short=box.children.length;
toast('a',{key:'k'});toast('b',{key:'k'});out.key=box.children.length;go(9000);
toast('one',{label:'x',go(){}});toast('two');toast('three');toast('four');out.three=box.children.map(c=>c._words);
go(20000);out.gone=box.children.length;
let done=false;const w=toast('waiting',{ms:120000,until:()=>done,label:'Look',go(){}});
go(10000);out.tucked=w.classList.contains('tucked');out.still=box.children.length;done=true;go(1100);out.settled=box.children.length;
const e=toast('could not save it');go(6000);out.err=box.children.length;
console.log(JSON.stringify(out));process.exit(0)"""
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-800:]
    o = json.loads(r.stdout)
    assert o["again"] == 1 and o["short"] == 0, "said three times is one, and it's gone in under four seconds"
    assert o["key"] == 1, "a newer word about the same thing takes its place"
    assert len(o["three"]) == 3 and "one" in o["three"], "three at most, and one with a button outlives good news"
    assert o["gone"] == 0
    assert o["tucked"] and o["still"] == 1 and o["settled"] == 0, "it waits as a pill and leaves when settled"
    assert o["err"] == 1, "a failure stays longer"


def test_news_and_background_work_stay_off_your_work():
    """Seen in the pictures of Chat and App Studio: "New in Bento" sat on the buttons being used, and
    a background download nobody asked for said it had failed."""
    js = ROOT / "agentos" / "ui" / "src" / "js"
    news = (js / "14-docs-setup.js").read_text()
    news = news[news.index("async function setupNews("):]
    assert "has-win" in news[:1600] and "until:()=>!bare()" in news[:1600]
    assert "ev.asked!==false||ev.ok" in (js / "04i-ownbrowser.js").read_text()
