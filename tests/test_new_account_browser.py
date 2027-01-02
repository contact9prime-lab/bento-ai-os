"""One browser, two accounts: what the last person left on screen isn't the next person's.

Reported as "when I'm setting up a new agent in a new account in the same computer ... the admin page which
I started off from setting the users are also coming in over there as soon as the new user logs in. I think
it is preserving the context of the previous user". The server side was clean (a new account's own settings
are empty); the browser kept one list of open windows for everybody."""
import json
import re
import subprocess
from pathlib import Path

UI = Path(__file__).resolve().parents[1] / "agentos" / "ui"


def test_signing_in_as_somebody_else_clears_what_the_last_person_left():
    page = (UI / "login.html").read_text()
    fn = page[page.index("var MINE="):page.index("// ---- sealed secrets")]
    assert "newPerson(d.id)" in page, "called when an account signs in"
    js = """
    const mk=()=>{const m={};return new Proxy(m,{get:(t,k)=>k==='getItem'?x=>(x in t?t[x]:null):k==='setItem'?(x,v)=>{t[x]=String(v)}:k==='removeItem'?x=>{delete t[x]}:t[k],ownKeys:t=>Object.keys(t),getOwnPropertyDescriptor:(t,k)=>({value:t[k],enumerable:true,configurable:true})})};
    var localStorage=mk(),sessionStorage=mk();
    """ + fn + """
    const seed=()=>{localStorage.setItem('session:desktop','{"wins":[{"id":"users"}]}');localStorage.setItem('session:draft:new','half a message');
      localStorage.setItem('company.look','{"theme":"nova"}');localStorage.setItem('settab','users');localStorage.setItem('glass','lite');localStorage.setItem('theme:aaa','porcelain')};
    const out={};
    seed();newPerson('aaa');out.first=Object.keys(localStorage).sort();          // nobody before: nothing is cleared
    newPerson('aaa');out.same=Object.keys(localStorage).sort();                  // the same person again
    newPerson('bbb');out.other=Object.keys(localStorage).sort();out.uid=localStorage.getItem('browser.uid');
    console.log(JSON.stringify(out));
    """
    got = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, timeout=30, check=True).stdout)
    assert "session:desktop" in got["first"] and "session:desktop" in got["same"], "your own desktop comes back"
    assert got["uid"] == "bbb"
    for gone in ("session:desktop", "session:draft:new", "company.look", "settab"):
        assert gone not in got["other"], gone
    assert "glass" in got["other"] and "theme:aaa" in got["other"], "the screen's own settings and the other account's theme stay"


def test_the_windows_that_come_back_are_the_signed_in_accounts():
    js = (UI / "src" / "js" / "04d-session.js").read_text()
    assert "uid: SESSION_UID" in js, "the arrangement is kept with its account"
    assert re.search(r"String\(s\.uid \|\| ''\) !== SESSION_UID", js), "and only that account gets it back"
    assert "SESSION_UID === null" in js, "nothing is saved before the account is known"
