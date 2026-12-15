"""An app's own database, live: a real server on a throwaway home, an app that declares its
tables, the consent screen that lists them, the app writing and reading rows inside its sandboxed
frame, what it is refused, App Studio's view of it, and `bento studio db`.

    .venv/bin/python packaging/dev/app-db/run.py OUT_DIR
"""
import asyncio
import html as H
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "packaging/dev/industries"))
import shots as S  # noqa: E402

S.PORT, S.BRAIN = 18871, 18872
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "/tmp/app-db")
OUT.mkdir(parents=True, exist_ok=True)

APP = """<!doctype html><html><head><meta charset="utf-8"><title>Expenses</title>
<script type="application/json" id="bento-db">
{"tables": {"expenses": {"title": "text", "amount": "real", "day": "date", "category": "text"}}}
</script>
<style>
 body{font:14px system-ui;margin:0;padding:16px;background:var(--bg,#fff);color:var(--txt,#111)}
 h1{font-size:18px;margin:0 0 12px} form{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:14px}
 input,select{padding:8px 10px;border:1px solid #ccc;border-radius:8px;font:inherit;min-width:0}
 input[name=title]{flex:2 1 160px} input[name=amount]{flex:1 1 90px}
 button{padding:8px 14px;border-radius:8px;border:0;background:#4f46e5;color:#fff;font:inherit}
 table{width:100%;border-collapse:collapse} td,th{padding:7px 6px;border-bottom:1px solid #eee;text-align:left}
 td.n,th.n{text-align:right;font-variant-numeric:tabular-nums} .tot{margin-top:10px;font-weight:600}
 .err{color:#b42318;font-size:12.5px;margin-top:8px}
</style></head><body>
<h1>Expenses</h1>
<form id="f"><input name="title" placeholder="What" required><input name="amount" type="number" step="0.01" placeholder="Amount" required>
<select name="category"><option>Food</option><option>Travel</option><option>Home</option></select><button>Add</button></form>
<table><thead><tr><th>Day</th><th>What</th><th>Category</th><th class="n">Amount</th></tr></thead><tbody id="rows"></tbody></table>
<div class="tot" id="tot"></div><div class="err" id="err"></div>
<script>
async function load(){
  const rows = await appDB.query('SELECT * FROM expenses ORDER BY id DESC LIMIT 50');
  document.getElementById('rows').replaceChildren(...rows.map(r=>{const tr=document.createElement('tr');
    for(const [v,c] of [[r.day,''],[r.title,''],[r.category,''],[Number(r.amount).toFixed(2),'n']]){const td=document.createElement('td');td.textContent=v;td.className=c;tr.appendChild(td)}return tr}));
  const t = await appDB.query('SELECT category, SUM(amount) AS s FROM expenses GROUP BY category ORDER BY s DESC');
  document.getElementById('tot').textContent = t.map(x=>x.category+' '+x.s.toFixed(2)).join(' · ');
}
document.getElementById('f').onsubmit = async e => {
  e.preventDefault(); const d = new FormData(e.target);
  try{ await appDB.insert('expenses', {title:d.get('title'), amount:+d.get('amount'), category:d.get('category'),
                                     day:new Date().toISOString().slice(0,10)}); e.target.reset(); load(); }
  catch(x){ document.getElementById('err').textContent = x.message; }
};
window.addEventListener('appdata', () => load());     // another open copy of the app wrote rows
(async()=>{ try{ await load(); }catch(x){ document.getElementById('err').textContent = x.message; } })();
</script></body></html>"""


def transcript(text: str, path: Path):
    page = ("<html><body style='margin:0;background:#0d1117'><pre style='margin:0;padding:20px;color:#e6edf3;"
            "font:14px/1.5 ui-monospace,Menlo,monospace;white-space:pre-wrap'>" + H.escape(text) + "</pre></body></html>")
    path.write_text(page)


async def run(base, aid, home):
    from playwright.async_api import async_playwright
    found = {}
    async with async_playwright() as pw:
        b = await pw.chromium.launch()
        for name, kw in S.SIZES:
            ctx = await b.new_context(**kw)
            p = await ctx.new_page()
            p.on("console", lambda m: m.type == "error" and print("console:", m.text, file=sys.stderr))
            p.on("pageerror", lambda e: print("pageerror:", e, file=sys.stderr))
            await S.boot(p, base)
            if name == "desk":
                # 1. App Studio: the permissions it asks for, then the consent screen with its tables
                await p.evaluate("aid=>{openApp('studio');setTimeout(()=>{studioSelect(aid);STUDIO.tab='perms';studioTab('perms')},900)}", aid)
                await p.locator(".st-db").first.wait_for(timeout=20000)
                await p.wait_for_timeout(700)
                await S.shot(p, OUT / f"appdb-studio-before-{name}.png")
                await p.evaluate("()=>studioReviewPerms()")
            else:
                await p.evaluate("aid=>reviewManifest(aid)", aid)
            await p.locator(".consent-db").first.wait_for(timeout=20000)
            await p.wait_for_timeout(600)
            await S.shot(p, OUT / f"appdb-consent-{name}.png")
            if name == "desk":
                await p.locator(".c-ok").click()
                await p.wait_for_timeout(1500)
            else:
                await p.locator(".c-cancel").click()
            # 2. the app in its window, writing and reading rows from inside its sandboxed frame
            await p.evaluate("()=>[...WM.wins.values()].forEach(w=>{try{closeWin(w)}catch(e){}})")
            await p.wait_for_timeout(600)
            await p.evaluate("aid=>openApp('ua_'+aid)", aid)
            fr = None
            for _ in range(60):
                fr = next((f for f in p.frames if "/api/apps/" in f.url and f.url.split("?")[0].endswith("/page")), None)
                if fr:
                    break
                await p.wait_for_timeout(250)
            await fr.wait_for_selector("#f", timeout=20000)
            if name == "desk":
                for t, a, c in (("Groceries", "62.40", "Food"), ("Train to Pune", "18.50", "Travel"), ("Lunch", "12.00", "Food")):
                    await fr.fill("input[name=title]", t)
                    await fr.fill("input[name=amount]", a)
                    await fr.select_option("select[name=category]", c)
                    await fr.click("button")
                    await p.wait_for_timeout(400)
                # what the app is refused, from inside its own frame
                found["refused"] = await fr.evaluate("""async()=>{const out={};
                  for(const [k,sql,op] of [['drop','DROP TABLE expenses','run'],['attach',"ATTACH DATABASE '/tmp/x' AS x",'run'],
                     ['bento',"SELECT * FROM sqlite_master",'query'],['write in query','DELETE FROM expenses','query']]){
                    try{ await (op==='run'?appDB.run(sql):appDB.query(sql)); out[k]='RAN' }catch(e){ out[k]=e.message } }
                  out.schema = await appDB.schema(); return out}""")
            await p.wait_for_timeout(900)
            await S.shot(p, OUT / f"appdb-app-{name}.png")
            if name == "desk":
                # 3. App Studio after: tables, row counts, size; never the rows
                # 3. App Studio after: tables, row counts, size; never the rows. Its preview and the
                # app's window are two frames of one app: a row added in one shows in the other.
                await p.evaluate("()=>[...WM.wins.values()].forEach(w=>{try{closeWin(w)}catch(e){}})")
                await p.wait_for_timeout(600)
                await p.evaluate("aid=>{openApp('studio');setTimeout(()=>{studioSelect(aid);STUDIO.tab='perms';studioTab('perms')},900)}", aid)
                await p.locator(".st-db").first.wait_for(timeout=20000)
                await p.wait_for_timeout(900)
                await S.shot(p, OUT / f"appdb-studio-after-{name}.png")
                await p.evaluate("aid=>openApp('ua_'+aid)", aid)
                await p.wait_for_timeout(2500)
                win = next(f for f in p.frames if "/api/apps/" in f.url and f.url.split("?")[0].endswith("/page")
                           and f != next(x for x in p.frames if "/api/apps/" in x.url))
                await win.fill("input[name=title]", "Electricity")
                await win.fill("input[name=amount]", "41.10")
                await win.select_option("select[name=category]", "Home")
                await win.click("button")
                await p.wait_for_timeout(1500)
                found["both_frames"] = [await f.evaluate("()=>document.querySelectorAll('#rows tr').length")
                                        for f in p.frames if "/api/apps/" in f.url and "/page" in f.url]
                await S.shot(p, OUT / f"appdb-two-frames-{name}.png")
            await ctx.close()
        # 4. the terminal face, rendered
        tr = OUT / "appdb-terminal.html"
        out = subprocess.run([S.PY, "-m", "agentos", "studio", "db", "Expenses"], env=S.env_for(home),
                             cwd=ROOT, capture_output=True, text=True).stdout
        transcript("$ bento studio db Expenses\n" + out, tr)
        ctx = await b.new_context(viewport={"width": 900, "height": 300}, device_scale_factor=2)
        p = await ctx.new_page()
        await p.goto(tr.as_uri())
        await p.screenshot(path=str(OUT / "appdb-terminal.png"), full_page=True)
        await b.close()
    found["terminal"] = out
    return found


procs, base = S.up(OUT / "home")
try:
    aid = S.post(base, "/api/apps", {"name": "Expenses", "icon": "", "description": "Where the money went",
                                     "html": APP})["id"]
    S.post(base, f"/api/apps/{aid}/manifest/propose", {})
    res = asyncio.run(run(base, aid, OUT / "home"))
    db = OUT / "home" / "appdb" / aid / "app.db"
    res["file"] = str(db.relative_to(OUT / "home"))
    res["file_first_bytes_plain_sqlite"] = db.read_bytes()[:16] == b"SQLite format 3\x00"
    print(json.dumps(res, indent=1, default=str))
finally:
    S.down(procs)
