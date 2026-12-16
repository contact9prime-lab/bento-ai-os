"""A stand-in site for the recordings run: a customer search, a result list, an account page
with a tab, a note and a Send button, and a sign-in page. Things sit at fixed places so the
run can press them through the Web window's picture.

    python site.py PORT [SECONDS_PER_PAGE]

GET /mode?v=2 moves and renames things (a redesign); v=3 takes the Send button away.
GET /sent is what was sent, as JSON. /portal is a sign-in that POSTs (an email, a password
and an access token in a plain text box); TOOK is what it was given."""
import http.server
import json
import sys
import time
import urllib.parse

DELAY = float(sys.argv[2]) if len(sys.argv) > 2 else 0.15
SENT: list = []
TOOK: list = []
MODE = {"v": "1"}
CSS = ("<style>body{font:16px system-ui;margin:0}h1{position:absolute;left:40px;top:30px;margin:0}"
       ".at{position:absolute}a.at,div.tab{display:block;width:300px;height:30px;line-height:30px}"
       "input,textarea,button{font:inherit}</style>")


def page(path: str, q: dict) -> str:
    v = MODE["v"]
    name = (q.get("n") or q.get("q") or [""])[0]
    if path == "/":
        return ("<title>Ledger</title><h1>Ledger</h1><form action='/find'>"
                "<label class='at' style='left:40px;top:90px' for='q'>Customer</label>"
                "<input class='at' style='left:40px;top:120px;width:300px;height:36px' id='q' name='q' placeholder='Search customers'>"
                "<button class='at' style='left:350px;top:120px;height:40px'>Find</button></form>")
    if path == "/find":
        time.sleep(DELAY)
        e = urllib.parse.quote(name)
        return (f"<title>Results</title><h1>Results for {name}</h1>"
                f"<a class='at' style='left:40px;top:120px' href='/c/1?n={e}'>{name} Traders</a>"
                f"<a class='at' style='left:40px;top:160px' href='/c/2?n={e}'>{name} Holdings</a>")
    if path.startswith("/c/"):
        time.sleep(DELAY)
        c = path[-1]
        top = 120 if v == "1" else 220          # v2: a banner pushes everything down
        banner = "" if v == "1" else "<div class='at' style='left:40px;top:110px;width:600px;height:90px;background:#fde68a'>New: statements are now monthly.</div>"
        send = ("" if v == "3" else
                f"<button class='at' style='left:40px;top:{top + 160}px;height:36px;width:170px' id='{'send' if v == '1' else 'btn-7f3'}' "
                f"onclick=\"fetch('/send?c={c}&n={urllib.parse.quote(name)}&note='+encodeURIComponent(document.getElementById('note').value))"
                f".then(()=>document.getElementById('ok').hidden=false)\">Send reminder</button>")
        return (f"<title>{name} account</title><h1>{name} account {c}</h1>{banner}"
                f"<div class='at tab' style='left:40px;top:{top}px;cursor:pointer;width:100px' "
                f"onclick=\"document.getElementById('inv').hidden=false\">Invoices</div>"
                f"<div id='inv' hidden><textarea class='at' style='left:40px;top:{top + 60}px;width:400px;height:80px' "
                f"aria-label='Note' id='note'></textarea>{send}"
                f"<p class='at' style='left:240px;top:{top + 160}px' id='ok' hidden>Reminder sent</p></div>")
    if path == "/login":
        return ("<title>Sign in</title><h1>Sign in</h1><form action='/home'>"
                "<input class='at' style='left:40px;top:120px;width:300px;height:36px' name='email' aria-label='Email'>"
                "<input class='at' style='left:40px;top:180px;width:300px;height:36px' type='password' name='pw' aria-label='Password'>"
                "<button class='at' style='left:40px;top:240px;height:40px'>Log in</button></form>")
    if path == "/home":
        time.sleep(DELAY)
        SENT.append({"signed_in": (q.get("email") or [""])[0], "pw_len": len((q.get("pw") or [""])[0])})
        return ("<title>Welcome</title><h1>Welcome back</h1>"
                "<a class='at' style='left:40px;top:120px' href='/statement'>Download statement</a>")
    if path == "/portal":
        return ("<title>Portal</title><h1>Portal sign-in</h1><form method='post' action='/portal'>"
                "<input class='at' style='left:40px;top:120px;width:300px;height:36px' name='email' aria-label='Email'>"
                "<input class='at' style='left:40px;top:180px;width:300px;height:36px' type='password' name='pw' aria-label='Password'>"
                "<input class='at' style='left:40px;top:240px;width:300px;height:36px' name='token' aria-label='Access token'>"
                "<button class='at' style='left:40px;top:300px;height:40px'>Log in</button></form>")
    if path == "/statement":
        return "<title>Statement</title><h1>Statement for March</h1>"
    return "<title>404</title>not here"


class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        kind = "text/html; charset=utf-8"
        if u.path == "/sent":
            body, kind = json.dumps(SENT), "application/json"
        elif u.path == "/took":
            body, kind = json.dumps(TOOK), "application/json"
        elif u.path == "/mode":
            MODE["v"] = (q.get("v") or ["1"])[0]
            body, kind = json.dumps(MODE), "application/json"
        elif u.path == "/send":
            SENT.append({"c": (q.get("c") or [""])[0], "n": (q.get("n") or [""])[0], "note": (q.get("note") or [""])[0]})
            body = "ok"
        else:
            body = "<!doctype html><meta charset=utf-8>" + CSS + page(u.path, q)
        b = body.encode()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        q = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace"))
        TOOK.append({k: (v or [""])[0] for k, v in q.items()})
        time.sleep(DELAY)
        b = ("<!doctype html><meta charset=utf-8>" + CSS + "<title>Welcome</title><h1>Welcome back</h1>"
             "<a class='at' style='left:40px;top:120px' href='/statement'>Download statement</a>").encode()
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.end_headers()
        self.wfile.write(b)


if __name__ == "__main__":
    http.server.ThreadingHTTPServer(("127.0.0.1", int(sys.argv[1])), H).serve_forever()
