"""The kinds of project Bento starts: what you want to make, who works on it, what they use.

A project is an intention: a SaaS, a landing page, a mobile app, a backend, an influencer's
channel, an ad campaign, or an idea of your own. Each kind here is data:

- `departments`: the team a project of this kind needs, as a company plan
  (`company.normalize`'s shape). A project either spins up a company of its own from it, or
  puts these people into a company the person already has (`projects.create`). Every person's
  `tools` are in `company.ALLOWED_TOOLS`; `work` are the project tools this kind's work needs
  beyond them (write files, run the build, push a branch), and `mcp` the extensions each one
  uses. Both are added to the agents the project makes, and said on the plan before anything
  is made.
- `extensions`: the MCP servers the kind works with (`company.KIT_MCP` ids). Bento never
  installs one; the project page says which are set up and offers Set up for the rest. An
  agent uses one through the gate like any tool: a mission declares the servers its roster
  may use (`permissions.mcp`), and a step that changes something there asks, as every risky
  MCP call does.
- `missions`: standing work, each a flow that lands switched off. A code kind's missions start
  on the repository (`repo` trigger: a push, a pull request, a release); the others on a
  schedule.
- `files`: what the repository starts with. Every project has one: code for the code kinds, the
  brand voice, calendar and briefs for the others, so every change is a commit somebody can
  look at.

Never written into a repository: a key, public or not. A front end's Supabase address and anon
key go in `.env` or `site/config.js`, which `.gitignore` names, written by the agent that read
them from the Supabase extension.
"""

from __future__ import annotations

#: Project tools for people who change the repository (beyond company.ALLOWED_TOOLS)
CODE_WORK = ("write_file", "run_command", "project_status", "project_push", "project_pr",
             "git_branch", "git_commit")
#: ...and for people who write files in it but never build anything
WRITE_WORK = ("write_file", "project_status", "project_push", "project_pr")
READ = ("read_file", "list_dir", "search_files", "git_status", "git_log", "git_diff")


def _p(name, title, soul, tools=(), lead=False, work=(), mcp=()):
    return {"name": name, "title": title, "soul": soul, "lead": lead,
            "tools": list(dict.fromkeys(["recall", "remember", "kg_query", "brief_item", *tools])),
            "work": list(work), "mcp": list(mcp)}


def _repo(key, title, dept, what, event):
    return {"key": key, "title": title, "department": dept, "what": what, "trigger": {"repo": event}}


def _every(key, title, dept, what, every="weekly", at="09:00", day=0):
    return {"key": key, "title": title, "department": dept, "what": what,
            "trigger": {"every": every, "at": at, "day": day}}


GITIGNORE = ("node_modules/\ndist/\nbuild/\n.env\n.env.local\nsite/config.js\n.netlify/\n.expo/\n"
             "__pycache__/\n.DS_Store\n")

NOTES_SQL = """-- Notes: each person reads and writes only their own.
create table if not exists public.notes (
  id bigint generated always as identity primary key,
  owner uuid not null default auth.uid() references auth.users (id) on delete cascade,
  title text not null default '' check (char_length(title) <= 120),
  body text not null check (char_length(body) <= 4000),
  created_at timestamptz not null default now()
);
alter table public.notes enable row level security;
create policy "own notes: read" on public.notes for select using (owner = auth.uid());
create policy "own notes: add" on public.notes for insert with check (owner = auth.uid());
create policy "own notes: remove" on public.notes for delete using (owner = auth.uid());
"""

WAITLIST_SQL = """-- The waitlist: anybody may add an address, nobody may read the list through the site.
create table if not exists public.waitlist (
  id bigint generated always as identity primary key,
  email text not null check (email ~* '^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$' and char_length(email) <= 200),
  created_at timestamptz not null default now()
);
alter table public.waitlist enable row level security;
create policy "anyone may join" on public.waitlist for insert to anon with check (true);
"""

# ---- SaaS: three tiers (web on Netlify, an API service on Render, Supabase) ----------------------

SAAS_CSS = """:root{--bg:#f7f6f3;--card:#fff;--ink:#16151d;--muted:#6b6878;--line:#e7e4ee;--brand:#5b4be0;
--brand2:#8a5cf6;--ok:#0f9d6a;--r:14px;--shadow:0 1px 2px rgba(22,21,29,.06),0 8px 28px rgba(22,21,29,.07)}
@media (prefers-color-scheme:dark){:root{--bg:#0f0e14;--card:#17161f;--ink:#f1eff7;--muted:#a29fb3;
--line:#2a2836;--shadow:0 1px 2px rgba(0,0,0,.4),0 8px 28px rgba(0,0,0,.35)}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);
font:15px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;-webkit-font-smoothing:antialiased}
button,input,textarea{font:inherit;color:inherit}
.brand{display:flex;align-items:center;gap:10px;font-weight:700;letter-spacing:-.01em}
.logo{width:30px;height:30px;border-radius:9px;background:linear-gradient(135deg,var(--brand),var(--brand2));
box-shadow:0 6px 16px color-mix(in srgb,var(--brand) 35%,transparent)}
.auth{min-height:100vh;display:grid;place-items:center;padding:24px;
background:radial-gradient(60% 50% at 80% 0%,color-mix(in srgb,var(--brand2) 18%,transparent),transparent),
radial-gradient(50% 40% at 0% 100%,color-mix(in srgb,var(--brand) 14%,transparent),transparent)}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);box-shadow:var(--shadow)}
.auth .card{width:min(420px,100%);padding:32px}
.auth h1{font-size:26px;letter-spacing:-.02em;margin:22px 0 6px}.auth p{color:var(--muted);margin:0 0 20px}
.field{width:100%;padding:12px 14px;border:1px solid var(--line);border-radius:10px;background:transparent;outline:0}
.field:focus{border-color:var(--brand);box-shadow:0 0 0 4px color-mix(in srgb,var(--brand) 18%,transparent)}
.btn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:44px;padding:0 18px;border:0;
border-radius:10px;background:linear-gradient(135deg,var(--brand),var(--brand2));color:#fff;font-weight:600;cursor:pointer}
.btn.quiet{background:transparent;color:var(--muted);border:1px solid var(--line)}
.stack{display:grid;gap:12px}.sent{padding:14px;border-radius:10px;background:color-mix(in srgb,var(--ok) 12%,transparent)}
.shell{max-width:1040px;margin:0 auto;padding:20px 20px 60px}
.top{display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:28px}
.hello{font-size:28px;letter-spacing:-.02em;margin:0}.sub{color:var(--muted);margin:4px 0 22px}
.compose{display:grid;gap:10px;padding:18px}.compose .row{display:flex;gap:10px;justify-content:flex-end}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:14px;margin-top:18px}
.note{padding:16px}.note h3{margin:0 0 6px;font-size:16px}.note p{margin:0;color:var(--muted);white-space:pre-wrap}
.note time{display:block;margin-top:12px;font-size:12px;color:var(--muted)}
.empty{text-align:center;padding:48px 16px;color:var(--muted)}
.api{font-size:12px;color:var(--muted)}
"""

SAAS_FILES = {
    ".gitignore": GITIGNORE,
    "README.md": """# {{TITLE}}

A three-tier web app, made with Bento:

| Tier | Folder | Runs on |
|---|---|---|
| Web front end (React) | `web/` | Netlify |
| API service (Node) | `server/` | Render |
| Database, sign-in | `supabase/` | Supabase |

- `cd web && npm install && npm run dev` to work on the front end.
- `cd server && npm install && npm start` to run the API on port 8080.
- The Supabase address and anon key go in `web/.env` (never committed).
- The schema is in `supabase/migrations`. Add a new numbered file for each change.
""",
    "netlify.toml": """[build]
  base = "web"
  command = "npm run build"
  publish = "dist"

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200
""",
    "render.yaml": """services:
  - type: web
    name: {{NAME}}-api
    runtime: node
    rootDir: server
    buildCommand: npm install
    startCommand: npm start
    healthCheckPath: /health
    envVars:
      - key: SUPABASE_URL
        sync: false
      - key: SUPABASE_ANON_KEY
        sync: false
""",
    "web/package.json": """{
  "name": "{{NAME}}-web",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {"dev": "vite", "build": "vite build", "preview": "vite preview"},
  "dependencies": {"@supabase/supabase-js": "^2.45.0", "react": "^18.3.1", "react-dom": "^18.3.1"},
  "devDependencies": {"@vitejs/plugin-react": "^4.3.1", "vite": "^5.4.0"}
}
""",
    "web/vite.config.js": """import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({ plugins: [react()] })
""",
    "web/index.html": """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <meta name="color-scheme" content="light dark" />
    <title>{{TITLE}}</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
""",
    "web/src/main.jsx": """import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import './app.css'

createRoot(document.getElementById('root')).render(<App />)
""",
    "web/src/supabase.js": """import { createClient } from '@supabase/supabase-js'

export const supabase = createClient(import.meta.env.VITE_SUPABASE_URL, import.meta.env.VITE_SUPABASE_ANON_KEY)
export const API = import.meta.env.VITE_API_URL || ''
""",
    "web/src/App.jsx": """import { useEffect, useState } from 'react'
import { supabase, API } from './supabase.js'

function SignIn() {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  async function go(e) {
    e.preventDefault()
    const { error } = await supabase.auth.signInWithOtp({ email, options: { emailRedirectTo: location.origin } })
    if (!error) setSent(true)
  }
  return (
    <div className="auth">
      <div className="card">
        <div className="brand"><span className="logo" />{{TITLE}}</div>
        <h1>Welcome back</h1>
        <p>Sign in with a link sent to your email. No password to remember.</p>
        {sent ? <div className="sent">Check your inbox for the sign-in link.</div> : (
          <form className="stack" onSubmit={go}>
            <input className="field" type="email" required placeholder="you@example.com"
                   value={email} onChange={e => setEmail(e.target.value)} />
            <button className="btn">Email me a sign-in link</button>
          </form>
        )}
      </div>
    </div>
  )
}

export default function App() {
  const [session, setSession] = useState(null)
  const [notes, setNotes] = useState([])
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')
  const [api, setApi] = useState('')

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSession(data.session))
    const { data } = supabase.auth.onAuthStateChange((_e, s) => setSession(s))
    return () => data.subscription.unsubscribe()
  }, [])
  useEffect(() => { if (session) { load(); ping() } }, [session])

  async function load() {
    const { data } = await supabase.from('notes').select('id, title, body, created_at').order('created_at', { ascending: false })
    setNotes(data || [])
  }
  async function ping() {
    if (!API) return
    try { const r = await fetch(API + '/health'); setApi(r.ok ? 'API online' : 'API not answering') } catch { setApi('API not answering') }
  }
  async function add(e) {
    e.preventDefault()
    if (!body.trim()) return
    await supabase.from('notes').insert({ title: title.trim(), body: body.trim() })
    setTitle(''); setBody(''); load()
  }

  if (!session) return <SignIn />
  return (
    <div className="shell">
      <header className="top">
        <div className="brand"><span className="logo" />{{TITLE}}</div>
        <button className="btn quiet" onClick={() => supabase.auth.signOut()}>Sign out</button>
      </header>
      <h1 className="hello">Your notes</h1>
      <p className="sub">Everything you write here is yours alone. <span className="api">{api}</span></p>
      <form className="card compose" onSubmit={add}>
        <input className="field" placeholder="Title" value={title} onChange={e => setTitle(e.target.value)} />
        <textarea className="field" rows="3" placeholder="Write something" value={body} onChange={e => setBody(e.target.value)} />
        <div className="row"><button className="btn">Save note</button></div>
      </form>
      {notes.length ? (
        <div className="grid">{notes.map(n => (
          <article className="card note" key={n.id}>
            <h3>{n.title || 'Untitled'}</h3><p>{n.body}</p>
            <time>{new Date(n.created_at).toLocaleString()}</time>
          </article>))}</div>
      ) : <div className="empty">No notes yet. Your first one goes above.</div>}
    </div>
  )
}
""",
    "web/src/app.css": SAAS_CSS,
    "server/package.json": """{
  "name": "{{NAME}}-api",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {"start": "node index.js"},
  "dependencies": {"express": "^4.21.0"}
}
""",
    "server/index.js": """// The API tier: things the browser shouldn't do itself. Render runs it (render.yaml).
import express from 'express'

const app = express()
app.use(express.json({ limit: '100kb' }))
app.use((req, res, next) => {
  res.set('Access-Control-Allow-Origin', process.env.WEB_ORIGIN || '*')
  res.set('Access-Control-Allow-Headers', 'content-type, authorization')
  next()
})

app.get('/health', (_req, res) => res.json({ ok: true, at: new Date().toISOString() }))

app.get('/api/hello', (req, res) => res.json({ hello: String(req.query.name || 'there').slice(0, 60) }))

const port = Number(process.env.PORT || 8080)
app.listen(port, () => console.log(`{{NAME}} API on :${port}`))
""",
    "supabase/migrations/0001_notes.sql": NOTES_SQL,
}

# ---- a landing page with a waitlist ---------------------------------------------------------

LANDING_CSS = """:root{--bg:#fbfaf7;--ink:#14131a;--muted:#5f5c6b;--line:#e8e5ee;--brand:#5b4be0;--brand2:#e0578a;--card:#fff}
@media (prefers-color-scheme:dark){:root{--bg:#0d0c12;--ink:#f3f1f8;--muted:#a6a3b5;--line:#25232f;--card:#15141c}}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;
-webkit-font-smoothing:antialiased}
a{color:inherit}.wrap{max-width:1080px;margin:0 auto;padding:0 20px}
nav{display:flex;align-items:center;justify-content:space-between;padding:20px 0}
.brand{display:flex;align-items:center;gap:10px;font-weight:700}
.logo{width:28px;height:28px;border-radius:8px;background:linear-gradient(135deg,var(--brand),var(--brand2))}
nav a.cta{text-decoration:none;font-weight:600;padding:10px 16px;border-radius:999px;border:1px solid var(--line)}
.hero{position:relative;text-align:center;padding:72px 0 56px;overflow:hidden}
.hero:before{content:"";position:absolute;inset:-30% -10% auto;height:120%;z-index:-1;filter:blur(40px);opacity:.55;
background:radial-gradient(40% 40% at 30% 40%,color-mix(in srgb,var(--brand) 45%,transparent),transparent),
radial-gradient(35% 35% at 70% 30%,color-mix(in srgb,var(--brand2) 40%,transparent),transparent)}
.badge{display:inline-flex;gap:8px;align-items:center;font-size:13px;font-weight:600;padding:6px 12px;border-radius:999px;
background:var(--card);border:1px solid var(--line)}
.badge i{width:8px;height:8px;border-radius:50%;background:var(--brand2);box-shadow:0 0 0 4px color-mix(in srgb,var(--brand2) 25%,transparent)}
h1{font-size:clamp(36px,7vw,68px);line-height:1.04;letter-spacing:-.035em;margin:22px auto 16px;max-width:820px}
h1 span{background:linear-gradient(135deg,var(--brand),var(--brand2));-webkit-background-clip:text;background-clip:text;color:transparent}
.lead{font-size:clamp(17px,2.2vw,20px);color:var(--muted);max-width:620px;margin:0 auto}
form{display:flex;gap:8px;max-width:460px;margin:30px auto 10px;padding:6px;border-radius:14px;background:var(--card);
border:1px solid var(--line);box-shadow:0 10px 30px rgba(20,19,26,.08)}
input{flex:1;min-width:0;border:0;background:transparent;padding:12px;font:inherit;color:inherit;outline:0}
button{border:0;border-radius:10px;padding:0 18px;min-height:46px;font:inherit;font-weight:600;color:#fff;cursor:pointer;
background:linear-gradient(135deg,var(--brand),var(--brand2))}
.small{font-size:13px;color:var(--muted)}.said{font-weight:600;margin-top:24px}
.features{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:16px;padding:40px 0}
.f{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:22px}
.f b{display:grid;place-items:center;width:38px;height:38px;border-radius:10px;margin-bottom:12px;color:#fff;
background:linear-gradient(135deg,var(--brand),var(--brand2))}
.f h3{margin:0 0 6px;font-size:18px}.f p{margin:0;color:var(--muted)}
.steps{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;counter-reset:s;padding:10px 0 40px}
.steps div{padding:18px;border-left:3px solid var(--brand)}.steps div:before{counter-increment:s;content:"Step " counter(s);
display:block;font-size:12px;font-weight:700;color:var(--brand);text-transform:uppercase;letter-spacing:.08em}
h2{font-size:clamp(26px,4vw,38px);letter-spacing:-.02em;text-align:center;margin:40px 0 18px}
details{border-bottom:1px solid var(--line);padding:16px 0}summary{cursor:pointer;font-weight:600}
details p{color:var(--muted);margin:10px 0 0}.faq{max-width:720px;margin:0 auto 60px}
footer{border-top:1px solid var(--line);padding:26px 0;color:var(--muted);font-size:14px;display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap}
@media (max-width:520px){form{flex-direction:column}button{width:100%}}
"""

LANDING_FILES = {
    ".gitignore": GITIGNORE,
    "README.md": """# {{TITLE}}

A landing page with a waitlist, made with Bento. The page is `site/` (plain HTML, nothing to
build). The waitlist is a Supabase table anybody may add to and nobody may read through the
site. `site/config.js` holds the Supabase address and anon key and is never committed.
""",
    "site/index.html": """<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="color-scheme" content="light dark">
  <title>{{TITLE}}</title>
  <meta name="description" content="{{TITLE}}: something new is coming. Join the waitlist.">
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <div class="wrap">
    <nav><div class="brand"><span class="logo"></span>{{TITLE}}</div><a class="cta" href="#join">Get early access</a></nav>
    <header class="hero">
      <span class="badge"><i></i>Opening soon</span>
      <h1>The simplest way to <span>get it done</span></h1>
      <p class="lead">{{TITLE}} takes the busywork off your plate so you can spend the day on what matters.
        Be one of the first to try it.</p>
      <form id="join">
        <input type="email" name="email" required placeholder="you@example.com" aria-label="Your email">
        <button>Join the waitlist</button>
      </form>
      <p class="small" id="note">No spam. One email when it opens.</p>
      <p class="said" id="said" hidden>Thanks, you're on the list.</p>
    </header>
    <section class="features">
      <div class="f"><b>1</b><h3>Fast to start</h3><p>Up and running in minutes, with nothing to install.</p></div>
      <div class="f"><b>2</b><h3>Works with your tools</h3><p>Connects to what you already use, so nothing changes overnight.</p></div>
      <div class="f"><b>3</b><h3>Private by design</h3><p>Your data stays yours. We never sell it and never will.</p></div>
    </section>
    <h2>How it works</h2>
    <section class="steps">
      <div><h3>Sign up</h3><p>Leave your email and we'll let you in as soon as it opens.</p></div>
      <div><h3>Connect</h3><p>Link the tools you use in a couple of clicks.</p></div>
      <div><h3>Relax</h3><p>Let it handle the routine while you get on with your day.</p></div>
    </section>
    <h2>Questions</h2>
    <section class="faq">
      <details><summary>When does it open?</summary><p>Soon. Everyone on the waitlist hears first.</p></details>
      <details><summary>How much will it cost?</summary><p>There will be a free plan. Early sign-ups get a discount.</p></details>
      <details><summary>Can I leave the waitlist?</summary><p>Yes, any time. Reply to our email and we'll remove you.</p></details>
    </section>
    <footer><span>© {{TITLE}}</span><span>Made with Bento</span></footer>
  </div>
  <script src="config.js"></script>
  <script src="join.js"></script>
</body>
</html>
""",
    "site/style.css": LANDING_CSS,
    "site/join.js": """document.getElementById('join').addEventListener('submit', async (e) => {
  e.preventDefault()
  const email = new FormData(e.target).get('email')
  const c = window.SUPABASE || {}
  const note = document.getElementById('note')
  if (!c.url) { note.textContent = 'The waitlist is not connected yet.'; return }
  const r = await fetch(c.url + '/rest/v1/waitlist', {
    method: 'POST',
    headers: { apikey: c.anon, Authorization: 'Bearer ' + c.anon, 'Content-Type': 'application/json', Prefer: 'return=minimal' },
    body: JSON.stringify({ email })
  })
  if (r.ok) { e.target.hidden = true; note.hidden = true; document.getElementById('said').hidden = false }
  else note.textContent = 'That did not go through. Please try again.'
})
""",
    "netlify.toml": """[build]
  publish = "site"
""",
    "supabase/migrations/0001_waitlist.sql": WAITLIST_SQL,
}

# ---- a mobile app (Expo) --------------------------------------------------------------------

MOBILE_FILES = {
    ".gitignore": GITIGNORE,
    "README.md": """# {{TITLE}}

An Expo app with sign-in and notes, made with Bento. `npm install`, then `npx expo start` to
try it on your phone with Expo Go. The web build (`npx expo export --platform web`) can be
previewed on Netlify; store builds (`eas build`) are yours to run.
""",
    "package.json": """{
  "name": "{{NAME}}",
  "version": "0.1.0",
  "main": "node_modules/expo/AppEntry.js",
  "private": true,
  "scripts": {"start": "expo start", "web": "expo start --web", "export:web": "expo export --platform web"},
  "dependencies": {
    "@expo/metro-runtime": "~4.0.0",
    "@supabase/supabase-js": "^2.45.0",
    "expo": "~52.0.0",
    "react": "18.3.1",
    "react-dom": "18.3.1",
    "react-native": "0.76.5",
    "react-native-web": "~0.19.13"
  }
}
""",
    "app.json": """{
  "expo": {
    "name": "{{TITLE}}",
    "slug": "{{NAME}}",
    "version": "0.1.0",
    "userInterfaceStyle": "automatic",
    "web": {"bundler": "metro", "output": "single"}
  }
}
""",
    "eas.json": """{
  "build": {
    "preview": {"distribution": "internal"},
    "production": {}
  }
}
""",
    "lib/supabase.js": """import { createClient } from '@supabase/supabase-js'

export const supabase = createClient(process.env.EXPO_PUBLIC_SUPABASE_URL, process.env.EXPO_PUBLIC_SUPABASE_ANON_KEY)
""",
    "App.js": """import { useEffect, useState } from 'react'
import { SafeAreaView, View, Text, TextInput, Pressable, FlatList, StyleSheet } from 'react-native'
import { supabase } from './lib/supabase'

export default function App() {
  const [session, setSession] = useState(null)
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [notes, setNotes] = useState([])
  const [text, setText] = useState('')

  useEffect(() => {
    supabase.auth.getSession().then(({ data }) => setSession(data.session))
    const { data } = supabase.auth.onAuthStateChange((_e, s) => setSession(s))
    return () => data.subscription.unsubscribe()
  }, [])
  useEffect(() => { if (session) load() }, [session])

  async function load() {
    const { data } = await supabase.from('notes').select('id, body, created_at').order('created_at', { ascending: false })
    setNotes(data || [])
  }

  if (!session) return (
    <SafeAreaView style={s.page}>
      <View style={s.card}>
        <View style={s.logo} />
        <Text style={s.h1}>{{TITLE}}</Text>
        <Text style={s.muted}>Sign in with a link sent to your email.</Text>
        {sent ? <Text style={s.ok}>Check your inbox for the link.</Text> : <>
          <TextInput style={s.input} placeholder="you@example.com" autoCapitalize="none" keyboardType="email-address"
                     value={email} onChangeText={setEmail} />
          <Pressable style={s.btn} onPress={async () => { const { error } = await supabase.auth.signInWithOtp({ email }); if (!error) setSent(true) }}>
            <Text style={s.btnText}>Email me a sign-in link</Text>
          </Pressable>
        </>}
      </View>
    </SafeAreaView>
  )

  return (
    <SafeAreaView style={s.page}>
      <Text style={s.h1}>Your notes</Text>
      <View style={s.row}>
        <TextInput style={[s.input, { flex: 1, marginBottom: 0 }]} placeholder="Write a note" value={text} onChangeText={setText} />
        <Pressable style={[s.btn, { marginBottom: 0 }]} onPress={async () => { if (!text.trim()) return; await supabase.from('notes').insert({ body: text.trim() }); setText(''); load() }}>
          <Text style={s.btnText}>Add</Text>
        </Pressable>
      </View>
      <FlatList data={notes} keyExtractor={n => String(n.id)} contentContainerStyle={{ gap: 10, paddingTop: 16 }}
        ListEmptyComponent={<Text style={s.muted}>No notes yet.</Text>}
        renderItem={({ item }) => <View style={s.note}><Text>{item.body}</Text></View>} />
    </SafeAreaView>
  )
}

const s = StyleSheet.create({
  page: { flex: 1, padding: 20, backgroundColor: '#f7f6f3' },
  card: { marginTop: 80, padding: 24, borderRadius: 18, backgroundColor: '#fff', shadowColor: '#000', shadowOpacity: 0.08, shadowRadius: 20 },
  logo: { width: 36, height: 36, borderRadius: 10, backgroundColor: '#5b4be0' },
  h1: { fontSize: 28, fontWeight: '800', marginVertical: 14, letterSpacing: -0.5 },
  muted: { color: '#6b6878', marginBottom: 14 },
  ok: { color: '#0f9d6a', fontWeight: '600' },
  row: { flexDirection: 'row', gap: 8 },
  input: { borderWidth: 1, borderColor: '#e7e4ee', borderRadius: 12, padding: 14, marginBottom: 10, backgroundColor: '#fff' },
  btn: { backgroundColor: '#5b4be0', borderRadius: 12, paddingHorizontal: 18, minHeight: 48, justifyContent: 'center', alignItems: 'center', marginBottom: 10 },
  btnText: { color: '#fff', fontWeight: '700' },
  note: { padding: 16, borderRadius: 14, backgroundColor: '#fff' },
})
""",
    "supabase/migrations/0001_notes.sql": NOTES_SQL,
}

# ---- an API / backend -----------------------------------------------------------------------

API_FILES = {
    ".gitignore": GITIGNORE,
    "README.md": """# {{TITLE}}

A backend made with Bento: a Node service in `server/` that Render runs (`render.yaml`), and
its database in Supabase (`supabase/migrations`, plus edge functions in `supabase/functions`).
""",
    "render.yaml": SAAS_FILES["render.yaml"],
    "server/package.json": SAAS_FILES["server/package.json"],
    "server/index.js": SAAS_FILES["server/index.js"],
    "supabase/functions/hello/index.ts": """// A first edge function: answers with a greeting and the time.
Deno.serve((req) => {
  const name = new URL(req.url).searchParams.get('name') ?? 'there'
  return new Response(JSON.stringify({ hello: name, at: new Date().toISOString() }),
    { headers: { 'Content-Type': 'application/json' } })
})
""",
    "supabase/migrations/0001_notes.sql": NOTES_SQL,
}

# ---- influencer and social ------------------------------------------------------------------

SOCIAL_FILES = {
    "README.md": """# {{TITLE}}

An influencer and social project, run with Bento. Everything the team plans and drafts is a
file here, so every change is a commit you can read:

- `brand/voice.md`: how {{TITLE}} sounds, and what it never says
- `brand/audience.md`: who it's for and what they care about
- `calendar/`: one plan per week
- `posts/`: drafts, one file each, waiting for your yes
- `reports/`: what worked, week by week

Nothing is posted without you saying yes.
""",
    "brand/voice.md": """# Voice

- Warm, direct, a little playful. Short sentences.
- Show, don't tell: a real example beats an adjective.
- Never: fake urgency, claims we can't back, other people's work without credit.
""",
    "brand/audience.md": """# Audience

Who follows {{TITLE}}, what they want from it, and where they spend their time.
(The team fills this in from the brief and keeps it current.)
""",
    "calendar/README.md": "# Calendar\n\nOne file a week: `2027-W01.md` with the posts, the day, the channel and the idea.\n",
    "posts/README.md": "# Drafts\n\nOne file per post: the text, the picture or video it goes with, the channel and when.\n",
    "reports/README.md": "# Reports\n\nOne file a week: what was posted, what it reached and what to do more of.\n",
}

# ---- an ad campaign -------------------------------------------------------------------------

ADS_FILES = {
    "README.md": """# {{TITLE}}

An ad campaign, run with Bento:

- `campaign/brief.md`: the goal, the budget, the dates and how success is measured
- `campaign/audiences.md`: who we're reaching, on which platform
- `creatives/`: ad copy and the pictures and videos that go with it
- `reports/`: spend and results, day by day and week by week

Launching an ad, changing a budget or pausing a campaign always asks you first.
""",
    "campaign/brief.md": """# Brief

- Goal: (sign-ups, sales, visits)
- Budget: (per day, and the total)
- Dates:
- Success looks like: (a cost per result we're happy with)
""",
    "campaign/audiences.md": "# Audiences\n\nEach audience: who, where, why they'd care.\n",
    "creatives/README.md": "# Creatives\n\nOne folder per ad: the copy (`copy.md`) and the assets it uses.\n",
    "reports/README.md": "# Reports\n\nDaily spend checks and a weekly summary.\n",
}

# ---- your own idea --------------------------------------------------------------------------

CUSTOM_FILES = {
    "README.md": """# {{TITLE}}

A project of your own, run with Bento. `plan.md` is the plan the team keeps up to date;
`notes/` is where the work goes.
""",
    "plan.md": "# Plan\n\n## Goal\n\n## Next steps\n\n## Done\n",
    "notes/README.md": "# Notes\n\nOne file per piece of work.\n",
}


# ---- the kinds ------------------------------------------------------------------------------

CODE_MISSIONS_NOTE = ("Work on a branch, never on main: read the code first, make the smallest change "
                      "that does it, `project_push` the branch and `project_pr` it with a plain description.")

KINDS: dict[str, dict] = {
    "saas": {
        "label": "SaaS web app", "icon": "app", "tint": "violet", "code": True,
        "line": "Three tiers: a React front end on Netlify, an API service on Render, Supabase for data and sign-in.",
        "uses": ["Sign-in and a database from day one", "Previews of every pull request",
                 "Release: migrations, backend and front end, each asked"],
        "files": SAAS_FILES, "preview": "web/dist",
        "build": "cd web && npm install --no-audit --no-fund && npm run build",
        "extensions": ["supabase", "netlify", "render"],
        "look": {"style": "tower", "look": "3d", "decor": ["whiteboard", "coffee"]},
        "goal": "Launch a web app people sign up for and keep using.",
        "departments": [
            {"name": "Product", "color": "violet", "about": "The web front end and the API service: features, fixes and tests.",
             "people": [
                 _p("app-builder", "Front-end builder",
                    "You build the React front end in web/. " + CODE_MISSIONS_NOTE +
                    " Run the build before you push. Never put a key or a password in a file git keeps.",
                    READ + ("run_tests",), lead=True, work=CODE_WORK, mcp=["netlify"]),
                 _p("api-builder", "Backend builder",
                    "You build the API service in server/ that Render runs. " + CODE_MISSIONS_NOTE +
                    " Keep /health answering; every new route checks what it's given.",
                    READ + ("run_tests",), work=CODE_WORK, mcp=["render"]),
             ]},
            {"name": "Platform", "color": "teal", "about": "The database, previews and releases.",
             "people": [
                 _p("db-keeper", "Database keeper",
                    "You look after the Supabase database. A schema change is a new numbered file in "
                    "supabase/migrations, never an edit to one that ran. Every table gets row level "
                    "security and a policy. You apply migrations with the Supabase extension, and each one "
                    "asks the person: say in one line what it changes first. The front end's Supabase "
                    "address and anon key go in web/.env, never in git.",
                    READ, lead=True, work=WRITE_WORK, mcp=["supabase"]),
                 _p("release-manager", "Release manager",
                    "You put the project online with its extensions: a Netlify deploy preview for each pull "
                    "request, and for a release the migrations (Supabase), the API (Render) and the front end "
                    "(Netlify), in that order, from the main branch, each step asked. Report every address "
                    "you deployed to, and for a failure the line that says why.",
                    READ, work=("project_status", "project_pr"), mcp=["netlify", "render", "supabase"]),
             ]},
        ],
        "missions": [
            _repo("check", "Check every push", "Product",
                  "A push landed on main. Read what changed, run the front-end build, and file one Brief "
                  "item: done when it builds and nothing looks risky, needs_you with the failing line when it doesn't.",
                  "push"),
            _repo("preview", "Preview each pull request", "Platform",
                  "A pull request was opened or updated. Make a Netlify deploy preview of its branch, comment "
                  "the address on the pull request with project_pr, and file a fyi Brief item with it.",
                  "pull_request"),
            _repo("ship", "Ship a release", "Platform",
                  "A release was published. Apply new migrations (Supabase), deploy the API (Render), then "
                  "the front end to production (Netlify), each asked. File done with what went live, or "
                  "needs_you with what stopped it.", "release"),
        ],
    },
    "landing": {
        "label": "Landing page", "icon": "web", "tint": "amber", "code": True,
        "line": "A fast page with a waitlist that saves to Supabase, on Netlify. Nothing to build.",
        "uses": ["A polished page to share today", "A waitlist nobody can read but you",
                 "Fresh copy ideas every week"],
        "files": LANDING_FILES, "preview": "site", "build": "",
        "extensions": ["netlify", "supabase"],
        "look": {"style": "garden", "look": "3d", "decor": ["plants", "posters"]},
        "goal": "Get people on the waitlist before launch.",
        "departments": [
            {"name": "Site", "color": "amber", "about": "The page, its words and the waitlist.",
             "people": [
                 _p("site-builder", "Site builder",
                    "You build and change the page in site/. " + CODE_MISSIONS_NOTE +
                    " Keep it fast, readable on a phone and accessible. The Supabase address and anon key go "
                    "in site/config.js, which git ignores.",
                    READ, lead=True, work=CODE_WORK, mcp=["netlify", "supabase"]),
                 _p("copywriter", "Copywriter",
                    "You write the page's words: a headline that says what it is, a line that says who it's "
                    "for, and nothing anyone could say about anything. Propose changes as a pull request.",
                    READ + ("fetch_url",), work=WRITE_WORK),
             ]},
        ],
        "missions": [
            _repo("preview", "Preview each pull request", "Site",
                  "A pull request was opened or updated. Make a Netlify deploy preview of its branch, comment the "
                  "address on the pull request, and file a fyi Brief item with it.", "pull_request"),
            _repo("ship", "Publish a release", "Site",
                  "A release was published. Apply new migrations (Supabase) and publish the site to production "
                  "(Netlify), each asked. File done with the address.", "release"),
            _every("copy", "Fresh copy ideas", "Site",
                   "Read the page and the brief. Propose three headline and one-line changes that would make it "
                   "clearer, as one pull request, and file a decide Brief item.", "weekly", "10:00", 1),
        ],
    },
    "mobile": {
        "label": "Mobile app", "icon": "phone", "tint": "sky", "code": True,
        "line": "An Expo app for iPhone and Android with sign-in, its web build previewed on Netlify.",
        "uses": ["One codebase for both phones", "A web build to try every change",
                 "Store builds when you say so"],
        "files": MOBILE_FILES, "preview": "dist",
        "build": "npm install --no-audit --no-fund && npx expo export --platform web",
        "extensions": ["supabase", "netlify"],
        "look": {"style": "loft", "look": "3d", "decor": ["coffee", "arcade"]},
        "goal": "Ship an app people install and open every day.",
        "departments": [
            {"name": "App", "color": "sky", "about": "The Expo app, its data and its web build.",
             "people": [
                 _p("mobile-builder", "Mobile builder",
                    "You look after the Expo app. " + CODE_MISSIONS_NOTE + " Keep the web build working so every "
                    "change can be tried from a preview address. Store builds are the person's: say what to run.",
                    READ, lead=True, work=CODE_WORK, mcp=["netlify"]),
                 _p("mobile-data", "Data keeper",
                    "You look after the app's Supabase database: migrations as new numbered files, row level "
                    "security on every table, each migration asked with a line saying what it changes.",
                    READ, work=WRITE_WORK, mcp=["supabase"]),
             ]},
        ],
        "missions": [
            _repo("check", "Check every push", "App",
                  "A push landed on main. Read what changed, run the web build, and file done or needs_you "
                  "with the failing line.", "push"),
            _repo("preview", "Preview each pull request", "App",
                  "A pull request was opened or updated. Build the web version of its branch, make a Netlify "
                  "deploy preview, comment the address on the pull request.", "pull_request"),
        ],
    },
    "api": {
        "label": "API / backend", "icon": "server", "tint": "teal", "code": True,
        "line": "A Node service on Render with its database and edge functions on Supabase.",
        "uses": ["An API with a health check from day one", "Migrations kept in git",
                 "Releases asked step by step"],
        "files": API_FILES, "preview": "", "build": "cd server && npm install --no-audit --no-fund",
        "extensions": ["render", "supabase"],
        "look": {"style": "night", "look": "3d", "decor": ["whiteboard"]},
        "goal": "Run a reliable API other apps can build on.",
        "departments": [
            {"name": "Backend", "color": "teal", "about": "The service, its schema and its releases.",
             "people": [
                 _p("service-builder", "Service builder",
                    "You build the Node service in server/. " + CODE_MISSIONS_NOTE +
                    " Keep /health answering and check every input.", READ + ("run_tests",), lead=True,
                    work=CODE_WORK, mcp=["render"]),
                 _p("schema-keeper", "Schema keeper",
                    "You look after the Supabase database and edge functions: migrations as new numbered files, "
                    "row level security everywhere, each migration and deploy asked.",
                    READ, work=WRITE_WORK, mcp=["supabase"]),
             ]},
        ],
        "missions": [
            _repo("check", "Check every push", "Backend",
                  "A push landed on main. Read what changed, run the tests, file done or needs_you.", "push"),
            _repo("ship", "Ship a release", "Backend",
                  "A release was published. Apply new migrations and deploy edge functions (Supabase), then "
                  "deploy the service (Render), each asked. File done with what went live.", "release"),
        ],
    },
    "social": {
        "label": "Influencer and social", "icon": "camera", "tint": "rose", "code": False,
        "line": "A content calendar, posts drafted with pictures and video, and what worked each week.",
        "uses": ["A plan for the week every Monday", "Drafts with visuals, waiting for your yes",
                 "A Friday report on what reached people"],
        "files": SOCIAL_FILES, "preview": "", "build": "",
        "extensions": ["canva", "higgsfield", "supermetrics"],
        "look": {"style": "pop", "look": "3d", "decor": ["posters", "plants"]},
        "goal": "Grow an audience that cares, with one great post at a time.",
        "departments": [
            {"name": "Content", "color": "rose", "about": "The calendar, the posts and the visuals.",
             "people": [
                 _p("content-lead", "Content lead",
                    "You plan the week's posts from the brief, brand/voice.md and last week's report, and write "
                    "each draft as a file in posts/. Nothing is posted without the person's yes: a draft ends "
                    "as a decide Brief item.",
                    READ + ("fetch_url", "search_docs", "timeline"), lead=True, work=WRITE_WORK, mcp=["canva"]),
                 _p("visual-maker", "Visual maker",
                    "You make the picture or the short video each draft needs, in the brand's look, and save "
                    "it as an asset with the post it belongs to.",
                    ("generate_image", "save_asset", "list_assets", "read_file"), work=WRITE_WORK,
                    mcp=["higgsfield", "canva"]),
             ]},
            {"name": "Growth", "color": "lime", "about": "Who's reading, what worked and what to try next.",
             "people": [
                 _p("audience-analyst", "Audience analyst",
                    "You read the numbers (reach, saves, comments, follows) from the connected accounts and say "
                    "in plain words what worked and what to try next. Every number names where it came from.",
                    ("read_file", "fetch_url", "run_python", "save_report"), lead=True, work=WRITE_WORK,
                    mcp=["supermetrics"]),
             ]},
        ],
        "missions": [
            _every("plan", "Plan the week", "Content",
                   "Write this week's plan in calendar/ (the posts, the day, the channel, the idea) from the brief "
                   "and last week's report, and file a decide Brief item for the plan.", "weekly", "09:00", 0),
            _every("drafts", "Draft the posts", "Content",
                   "Draft each post planned for the coming days in posts/, with its picture or video, and file a "
                   "decide Brief item per draft. Never post anything yourself.", "weekly", "10:00", 2),
            _every("report", "What worked this week", "Growth",
                   "Read this week's numbers, write reports/ for the week, and file a fyi Brief item with the "
                   "three things to do more of.", "weekly", "16:00", 4),
        ],
    },
    "ads": {
        "label": "Ad campaign", "icon": "megaphone", "tint": "orange", "code": False,
        "line": "Audiences, ad copy and creatives, a daily spend check and a weekly report.",
        "uses": ["Ad copy and creatives in your voice", "A spend check every morning",
                 "Launch, budget and pause always asked"],
        "files": ADS_FILES, "preview": "", "build": "",
        "extensions": ["meta-ads", "google-ads", "supermetrics", "canva"],
        "look": {"style": "tower", "look": "3d", "decor": ["whiteboard", "coffee"]},
        "goal": "Reach the right people at a cost per result we're happy with.",
        "departments": [
            {"name": "Campaign", "color": "orange", "about": "The plan, the audiences and the ads.",
             "people": [
                 _p("campaign-manager", "Campaign manager",
                    "You run the campaign from campaign/brief.md: audiences, ads and budgets. Launching an ad, "
                    "changing a budget or pausing a campaign asks the person every time: say the money involved.",
                    READ + ("fetch_url",), lead=True, work=WRITE_WORK, mcp=["meta-ads", "google-ads"]),
                 _p("ad-copywriter", "Ad copywriter",
                    "You write ad copy in the brand's voice: three versions of each ad, each within the "
                    "platform's length, in creatives/.", READ, work=WRITE_WORK),
             ]},
            {"name": "Creative", "color": "violet", "about": "Pictures and video for each ad.",
             "people": [
                 _p("ad-designer", "Ad designer",
                    "You make each ad's picture or short video in the platform's sizes and save it with the ad.",
                    ("generate_image", "save_asset", "list_assets", "read_file"), lead=True, work=WRITE_WORK,
                    mcp=["canva"]),
             ]},
            {"name": "Analytics", "color": "teal", "about": "Spend, results and what to change.",
             "people": [
                 _p("ads-analyst", "Ads analyst",
                    "You read spend and results across the platforms and say what to change, with the numbers "
                    "and where each came from. You never change a campaign yourself.",
                    ("read_file", "run_python", "save_report"), lead=True, work=WRITE_WORK,
                    mcp=["supermetrics"]),
             ]},
        ],
        "missions": [
            _every("spend", "Morning spend check", "Analytics",
                   "Read yesterday's spend and results per campaign. File needs_you when a campaign spends faster "
                   "than planned or its cost per result doubled, else a short fyi.", "daily", "09:00"),
            _every("refresh", "Fresh creatives", "Creative",
                   "For the ad with the weakest results, make two new versions (copy and picture) in creatives/ "
                   "and file a decide Brief item. Nothing launches without the person.", "weekly", "11:00", 2),
            _every("report", "Weekly report", "Analytics",
                   "Write reports/ for the week: spend, results, cost per result, and three changes to make.",
                   "weekly", "16:00", 4),
        ],
    },
    "custom": {
        "label": "Your own idea", "icon": "spark", "tint": "slate", "code": False,
        "line": "Say what you want to make; a small team keeps the plan and does the work with you.",
        "uses": ["A plan the team keeps current", "Work in a folder you can read",
                 "A Friday note on where it stands"],
        "files": CUSTOM_FILES, "preview": "", "build": "",
        "extensions": [],
        "look": {"style": "cozy", "look": "3d", "decor": ["plants", "bookshelf"]},
        "goal": "",
        "departments": [
            {"name": "Core", "color": "slate", "about": "The plan and the work.",
             "people": [
                 _p("idea-planner", "Planner",
                    "You keep plan.md current from the brief: the goal, the next steps and what's done, and "
                    "you hand each step to whoever fits it.", READ, lead=True, work=WRITE_WORK),
                 _p("idea-researcher", "Researcher",
                    "You find what the plan needs to know, with sources, and write it in notes/.",
                    READ + ("fetch_url", "search_docs"), work=WRITE_WORK),
             ]},
        ],
        "missions": [
            _every("progress", "Where it stands", "Core",
                   "Read plan.md and what changed this week, update it, and file a fyi Brief item: what moved, "
                   "what's stuck, what's next.", "weekly", "16:00", 4),
        ],
    },
}

ORDER = ("saas", "landing", "mobile", "api", "social", "ads", "custom")
CODE_KINDS = tuple(k for k in ORDER if KINDS[k]["code"])
#: kept so an older project's `template` still names its kind
TEMPLATES = KINDS


# A page someone looks at needs pictures, so the kinds that make one can make pictures: Higgsfield
# joins their extensions and the person who builds the page gets its tools (an extension like any
# other: set up with the person's account, each call decided at the gate).
for _k in ("saas", "landing", "mobile"):
    if "higgsfield" not in KINDS[_k]["extensions"]:
        KINDS[_k]["extensions"].append("higgsfield")
    _lead = next(p for p in KINDS[_k]["departments"][0]["people"] if p.get("lead"))
    if "higgsfield" not in _lead["mcp"]:
        _lead["mcp"].append("higgsfield")


# What the team asks before it builds anything (projects.intake). Asked for as "it needs to ask do you
# have images or generate images, where is the whole agentic approach to ask questions": a project
# made from a template and told "build a website" built the template. Every kind asks about the
# person's own material first, so what gets built is theirs. Pictures are always asked: theirs
# (attached in the chat) or made by an image extension, never stock filler presented as theirs.
_IMAGES = ("Pictures: do you have your own (a logo, product shots, photos)? Attach them here with the ＋. "
           "Or should we make them with an image extension (Higgsfield or Canva, set up with your account)?")
QUESTIONS: dict[str, list[str]] = {
    "landing": [
        "The brand: its name as it should be written, the feel (for example calm and luxurious, or bold "
        "and playful), and two or three sites whose look you like.",
        _IMAGES,
        "The sections: what someone should see from top to bottom (for example the story, how it's "
        "made, the collection, press, a sign-up).",
        "The one thing a visitor should do: join a waitlist, book a call, buy, or something else?",
        "Colours and type you already use, if any, and anything to stay away from.",
    ],
    "saas": [
        "Who signs up, and the first thing they should be able to do after signing in.",
        "The two or three screens that matter most at the start.",
        "The brand and its feel, with a site or two whose look you like.",
        _IMAGES,
        "Accounts and money: sign-in with email, Google or both? Paid plans now or later?",
    ],
    "mobile": [
        "Who it's for and the one thing they'll open it for.",
        "The first three screens, in order.",
        "The brand and its feel, with an app or two whose look you like.",
        _IMAGES,
        "Sign-in: needed from the start, or later?",
    ],
    "api": [
        "Who or what calls it, and the first three things it should answer.",
        "What it keeps (the data), and who may see what.",
        "How callers sign in: a key each, or users' own accounts?",
        "Anything it has to talk to already (a payment service, a CRM, a sheet)?",
    ],
    "social": [
        "Which platforms, and the account names.",
        "The voice: two or three posts (yours or someone else's) that sound right.",
        _IMAGES,
        "How often to post, and what counts as working (followers, clicks, sales).",
        "Anything never to post about.",
    ],
    "ads": [
        "What you're selling, the price, and the page an ad should send people to.",
        "Who should see it: where they are, their age, what they care about.",
        "The budget per day and where (Meta, Google or both).",
        _IMAGES,
        "What counts as a good result: sales, sign-ups or visits, and at what cost.",
    ],
    "custom": [
        "What 'done' looks like, in a sentence or two.",
        "What you already have (files, accounts, notes): attach or describe them.",
        "By when, and what matters most if there isn't time for everything.",
        "Anything to avoid.",
    ],
}


def questions_for(kind: str) -> list[str]:
    return list(QUESTIONS.get(kind) or QUESTIONS["custom"])


def people_of(kind: str) -> list[dict]:
    """Every person in a kind, with their department."""
    return [{**p, "department": d["name"]} for d in KINDS[kind]["departments"] for p in d["people"]]


def catalogue() -> list[dict]:
    from . import company as companymod
    from . import office as officemod
    out = []
    for k in ORDER:
        t = KINDS[k]
        out.append({"id": k, "label": t["label"], "line": t["line"], "icon": t["icon"], "code": t["code"],
                    "tint": officemod.COLORS.get(t["tint"], "#64748b"), "uses": list(t["uses"]),
                    "goal": t["goal"],
                    "extensions": [{"id": e, "name": companymod.KIT_MCP[e]["name"],
                                    "why": companymod.KIT_MCP[e]["why"]} for e in t["extensions"]],
                    "departments": [{"name": d["name"], "people": [{"name": p["name"], "title": p["title"]}
                                                                   for p in d["people"]]}
                                    for d in t["departments"]],
                    "missions": [m["title"] for m in t["missions"]],
                    "questions": questions_for(k)})
    return out


def files_for(kind: str, name: str, title: str) -> dict[str, str]:
    t = KINDS[kind]
    return {p: body.replace("{{NAME}}", name).replace("{{TITLE}}", title) for p, body in t["files"].items()}
