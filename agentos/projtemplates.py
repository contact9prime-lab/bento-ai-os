"""The four kinds of project Bento starts: what files each begins with, how it is built,
where it goes, and which agents look after it.

A template is data. `projects.create` writes its files into a new folder, fills `{{NAME}}`
and `{{TITLE}}`, commits them and pushes the first commit; `team` names the specialists the
project's missions put on their roster (made once per account by `ensure_team`, never
overwritten); `missions` are the project's standing work, each a flow that lands switched off.

What a template never writes into the repository: the Supabase address and anon key. They
are written at build time into a file git ignores (`.env`, `site/config.js`), by
`projects.write_env`, so a repository never carries a key, public or not.
"""

from __future__ import annotations

# ---- the team: one set per account, shared by every project ----------------------------------

TEAM: dict[str, dict] = {
    "app-builder": {
        "soul": ("You build and change the project's code. Work on a branch, never on the main one: "
                 "read the code first, make the smallest change that does what was asked, run the "
                 "build or the tests, then `project_push` the branch and `project_pr` it with a plain "
                 "description of what changed and how to try it. Never put a key or a password in a "
                 "file that goes into git."),
        "tools": ["project_status", "project_push", "project_pr", "read_file", "write_file",
                  "list_dir", "search_files", "run_command", "run_tests", "git_status", "git_diff",
                  "git_log", "git_branch", "git_commit", "brief_item"],
        "max_steps": 30, "max_seconds": 1200},
    "db-keeper": {
        "soul": ("You look after the project's Supabase database. A change to the schema is a new file "
                 "in supabase/migrations named with the next number, never an edit to one that ran. "
                 "Every table gets row level security and a policy that says who may read and write. "
                 "Running migrations on the live database asks the person: say in one line what each "
                 "migration changes before you ask."),
        "tools": ["project_status", "project_migrate", "read_file", "write_file", "list_dir",
                  "search_files", "brief_item"],
        "max_steps": 20, "max_seconds": 600},
    "web-deployer": {
        "soul": ("You put the project on the web. A preview goes to its own Netlify address and never "
                 "touches the live site; production asks the person and goes only from the main branch "
                 "after the build passed. Report the address you deployed to and anything that failed, "
                 "with the line from the build that says why."),
        "tools": ["project_status", "project_preview", "project_ship", "project_pr", "read_file",
                  "list_dir", "brief_item"],
        "max_steps": 20, "max_seconds": 900},
    "mobile-builder": {
        "soul": ("You look after the project's Expo app. Keep it running on the web build as well as on "
                 "phones, so every change can be tried from a preview address. Builds for the app stores "
                 "are the person's: say what to run and why, never submit anything yourself."),
        "tools": ["project_status", "project_push", "project_pr", "project_preview", "read_file",
                  "write_file", "list_dir", "search_files", "run_command", "brief_item"],
        "max_steps": 30, "max_seconds": 1200},
}


GITIGNORE = "node_modules/\ndist/\n.env\n.env.local\nsite/config.js\n.netlify/\n.expo/\n"

NOTES_SQL = """-- Notes: each person reads and writes only their own.
create table if not exists public.notes (
  id bigint generated always as identity primary key,
  owner uuid not null default auth.uid() references auth.users (id) on delete cascade,
  body text not null check (char_length(body) <= 2000),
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


SAAS_FILES = {
    ".gitignore": GITIGNORE,
    "README.md": """# {{TITLE}}

A web app with sign-in and a notes table, made by Bento.

- `npm install`, then `npm run dev` to work on it.
- The Supabase address and key are written to `.env` by Bento when it builds (never committed).
- The schema is in `supabase/migrations`. Add a new file for each change.
""",
    "package.json": """{
  "name": "{{NAME}}",
  "private": true,
  "version": "0.1.0",
  "type": "module",
  "scripts": {"dev": "vite", "build": "vite build", "preview": "vite preview"},
  "dependencies": {"@supabase/supabase-js": "^2.45.0", "react": "^18.3.1", "react-dom": "^18.3.1"},
  "devDependencies": {"@vitejs/plugin-react": "^4.3.1", "vite": "^5.4.0"}
}
""",
    "vite.config.js": """import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({ plugins: [react()] })
""",
    "index.html": """<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{{TITLE}}</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.jsx"></script>
  </body>
</html>
""",
    "src/main.jsx": """import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import './app.css'

createRoot(document.getElementById('root')).render(<App />)
""",
    "src/supabase.js": """import { createClient } from '@supabase/supabase-js'

export const supabase = createClient(import.meta.env.VITE_SUPABASE_URL, import.meta.env.VITE_SUPABASE_ANON_KEY)
""",
    "src/App.jsx": """import { useEffect, useState } from 'react'
import { supabase } from './supabase.js'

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

  async function signIn(e) {
    e.preventDefault()
    const { error } = await supabase.auth.signInWithOtp({ email, options: { emailRedirectTo: location.origin } })
    if (!error) setSent(true)
  }

  async function add(e) {
    e.preventDefault()
    if (!text.trim()) return
    await supabase.from('notes').insert({ body: text.trim() })
    setText('')
    load()
  }

  if (!session) return (
    <main>
      <h1>{{TITLE}}</h1>
      {sent ? <p>Check your email for the sign-in link.</p> : (
        <form onSubmit={signIn}>
          <input type="email" required placeholder="you@example.com" value={email} onChange={e => setEmail(e.target.value)} />
          <button>Send me a sign-in link</button>
        </form>
      )}
    </main>
  )

  return (
    <main>
      <h1>{{TITLE}}</h1>
      <form onSubmit={add}>
        <input placeholder="Write a note" value={text} onChange={e => setText(e.target.value)} />
        <button>Add</button>
      </form>
      <ul>{notes.map(n => <li key={n.id}>{n.body}</li>)}</ul>
      <button className="quiet" onClick={() => supabase.auth.signOut()}>Sign out</button>
    </main>
  )
}
""",
    "src/app.css": """body { font-family: system-ui, sans-serif; background: #faf8f5; color: #1c1b22; margin: 0 }
main { max-width: 560px; margin: 10vh auto; padding: 0 16px }
form { display: flex; gap: 8px; margin: 16px 0 }
input { flex: 1; padding: 10px 12px; border: 1px solid #ccc; border-radius: 8px; font: inherit }
button { padding: 10px 14px; border: 0; border-radius: 8px; background: #4f46e5; color: #fff; font: inherit }
button.quiet { background: none; color: #4f46e5 }
li { padding: 8px 0; border-bottom: 1px solid #eee }
""",
    "netlify.toml": """[build]
  command = "npm run build"
  publish = "dist"

[[redirects]]
  from = "/*"
  to = "/index.html"
  status = 200
""",
    "supabase/migrations/0001_notes.sql": NOTES_SQL,
}

LANDING_FILES = {
    ".gitignore": GITIGNORE,
    "README.md": """# {{TITLE}}

A landing page with a waitlist, made by Bento. The page is `site/`; the waitlist is a
Supabase table anybody may add to and nobody may read through the site.
""",
    "site/index.html": """<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{{TITLE}}</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <main>
    <h1>{{TITLE}}</h1>
    <p class="line">Something new is coming. Leave your email and you'll hear first.</p>
    <form id="join">
      <input type="email" name="email" required placeholder="you@example.com">
      <button>Join the waitlist</button>
    </form>
    <p id="said" hidden>Thanks, you're on the list.</p>
  </main>
  <script src="config.js"></script>
  <script src="join.js"></script>
</body>
</html>
""",
    "site/style.css": """body { font-family: system-ui, sans-serif; background: #faf8f5; color: #1c1b22; margin: 0 }
main { max-width: 600px; margin: 18vh auto; padding: 0 16px; text-align: center }
h1 { font-size: clamp(32px, 6vw, 56px); margin: 0 0 12px }
.line { font-size: 18px; color: #555 }
form { display: flex; gap: 8px; margin: 24px auto; max-width: 440px }
input { flex: 1; padding: 12px; border: 1px solid #ccc; border-radius: 10px; font: inherit }
button { padding: 12px 16px; border: 0; border-radius: 10px; background: #4f46e5; color: #fff; font: inherit }
""",
    "site/join.js": """document.getElementById('join').addEventListener('submit', async (e) => {
  e.preventDefault()
  const email = new FormData(e.target).get('email')
  const c = window.SUPABASE || {}
  const r = await fetch(c.url + '/rest/v1/waitlist', {
    method: 'POST',
    headers: { apikey: c.anon, Authorization: 'Bearer ' + c.anon, 'Content-Type': 'application/json', Prefer: 'return=minimal' },
    body: JSON.stringify({ email })
  })
  if (r.ok) { e.target.hidden = true; document.getElementById('said').hidden = false }
})
""",
    "netlify.toml": """[build]
  publish = "site"
""",
    "supabase/migrations/0001_waitlist.sql": WAITLIST_SQL,
}

MOBILE_FILES = {
    ".gitignore": GITIGNORE,
    "README.md": """# {{TITLE}}

An Expo app with sign-in and a notes table, made by Bento. `npm install`, then
`npx expo start` to try it on your phone with Expo Go. Bento deploys the web build as a
preview; store builds (`eas build`) are yours to run.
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
import { SafeAreaView, Text, TextInput, Pressable, FlatList, StyleSheet } from 'react-native'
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
    const { data } = await supabase.from('notes').select('id, body').order('created_at', { ascending: false })
    setNotes(data || [])
  }

  if (!session) return (
    <SafeAreaView style={s.page}>
      <Text style={s.h1}>{{TITLE}}</Text>
      {sent ? <Text>Check your email for the sign-in link.</Text> : <>
        <TextInput style={s.input} placeholder="you@example.com" autoCapitalize="none" value={email} onChangeText={setEmail} />
        <Pressable style={s.btn} onPress={async () => { const { error } = await supabase.auth.signInWithOtp({ email }); if (!error) setSent(true) }}>
          <Text style={s.btnText}>Send me a sign-in link</Text>
        </Pressable>
      </>}
    </SafeAreaView>
  )

  return (
    <SafeAreaView style={s.page}>
      <Text style={s.h1}>{{TITLE}}</Text>
      <TextInput style={s.input} placeholder="Write a note" value={text} onChangeText={setText} />
      <Pressable style={s.btn} onPress={async () => { if (!text.trim()) return; await supabase.from('notes').insert({ body: text.trim() }); setText(''); load() }}>
        <Text style={s.btnText}>Add</Text>
      </Pressable>
      <FlatList data={notes} keyExtractor={n => String(n.id)} renderItem={({ item }) => <Text style={s.note}>{item.body}</Text>} />
    </SafeAreaView>
  )
}

const s = StyleSheet.create({
  page: { flex: 1, padding: 24, backgroundColor: '#faf8f5' },
  h1: { fontSize: 28, fontWeight: '700', marginVertical: 16 },
  input: { borderWidth: 1, borderColor: '#ccc', borderRadius: 10, padding: 12, marginBottom: 10 },
  btn: { backgroundColor: '#4f46e5', borderRadius: 10, padding: 14, alignItems: 'center', marginBottom: 16 },
  btnText: { color: '#fff', fontWeight: '600' },
  note: { paddingVertical: 10, borderBottomWidth: 1, borderColor: '#eee' },
})
""",
    "supabase/migrations/0001_notes.sql": NOTES_SQL,
}

API_FILES = {
    ".gitignore": GITIGNORE,
    "README.md": """# {{TITLE}}

A backend on Supabase, made by Bento: the schema in `supabase/migrations` and edge
functions in `supabase/functions`. Bento runs new migrations and deploys the functions
when you ship.
""",
    "supabase/functions/hello/index.ts": """// A first edge function: answers with a greeting and the time.
Deno.serve((req) => {
  const name = new URL(req.url).searchParams.get('name') ?? 'there'
  return new Response(JSON.stringify({ hello: name, at: new Date().toISOString() }),
    { headers: { 'Content-Type': 'application/json' } })
})
""",
    "supabase/migrations/0001_notes.sql": NOTES_SQL,
}


def _missions(build_line: str, preview: bool) -> list[dict]:
    """The project's standing work. `{project}` is filled with the project's name."""
    out = [
        {"key": "check", "title": "Check every push",
         "trigger": "push", "roster": ["app-builder"],
         "mission": ("A push landed on {project}'s main branch. Read what changed (`project_status`, then the diff), "
                     f"{build_line}, and file one Brief item: done when it builds and nothing looks risky, needs_you "
                     "with the failing line and the likely fix when it doesn't.")},
    ]
    if preview:
        out.append({"key": "preview", "title": "Preview each pull request",
                    "trigger": "pull_request", "roster": ["web-deployer"],
                    "mission": ("A pull request was opened or updated on {project}. Deploy that branch as a preview "
                                "(`project_preview` with the branch), comment the preview address on the pull request "
                                "with `project_pr`, and file a fyi Brief item with the address.")})
    out.append({"key": "ship", "title": "Ship a release",
                "trigger": "release", "roster": ["db-keeper", "web-deployer"] if preview else ["db-keeper"],
                "mission": ("A release was published on {project}. Run the new database migrations "
                            "(`project_migrate`, the person is asked)" + (", then deploy production "
                            "(`project_ship`, the person is asked)" if preview else ", then `project_ship` "
                            "to deploy the edge functions (the person is asked)") +
                            ". File a done Brief item with what went live, or needs_you with what stopped it.")})
    return out


TEMPLATES: dict[str, dict] = {
    "saas": {"label": "SaaS web app", "icon": "app",
             "line": "A React app with sign-in and a database, on Netlify and Supabase.",
             "files": SAAS_FILES, "targets": ["netlify", "supabase"],
             "build": "npm install --no-audit --no-fund && npm run build", "out": "dist",
             "env": "vite", "team": ["app-builder", "db-keeper", "web-deployer"],
             "missions": _missions("run the build (`run_command` npm run build in the project folder)", True)},
    "landing": {"label": "Landing site", "icon": "web",
                "line": "A page with a waitlist that saves to Supabase, on Netlify.",
                "files": LANDING_FILES, "targets": ["netlify", "supabase"],
                "build": "", "out": "site", "env": "static",
                "team": ["app-builder", "db-keeper", "web-deployer"],
                "missions": _missions("check the page still loads its form (read site/index.html)", True)},
    "mobile": {"label": "Mobile app", "icon": "phone",
               "line": "An Expo app for phones with sign-in, its web build previewed on Netlify.",
               "files": MOBILE_FILES, "targets": ["netlify", "supabase"],
               "build": "npm install --no-audit --no-fund && npx expo export --platform web", "out": "dist",
               "env": "expo", "team": ["mobile-builder", "db-keeper", "web-deployer"],
               "missions": _missions("run the web build (`run_command` npx expo export --platform web)", True)},
    "api": {"label": "API / backend", "icon": "server",
            "line": "Supabase only: the schema, migrations and edge functions.",
            "files": API_FILES, "targets": ["supabase"],
            "build": "", "out": "", "env": "", "team": ["app-builder", "db-keeper"],
            "missions": _missions("read the changed migrations and functions", False)},
}

ORDER = ("saas", "landing", "mobile", "api")


def catalogue() -> list[dict]:
    return [{"id": k, "label": TEMPLATES[k]["label"], "line": TEMPLATES[k]["line"], "icon": TEMPLATES[k]["icon"],
             "targets": list(TEMPLATES[k]["targets"]), "team": list(TEMPLATES[k]["team"]),
             "missions": [m["title"] for m in TEMPLATES[k]["missions"]]} for k in ORDER]


def files_for(tid: str, name: str, title: str) -> dict[str, str]:
    t = TEMPLATES[tid]
    return {p: body.replace("{{NAME}}", name).replace("{{TITLE}}", title) for p, body in t["files"].items()}
