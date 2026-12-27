/* ================= what the agent is doing, right now =================
   A turn is mostly waiting, and every surface that showed the waiting showed
   the same three words — "Aria is working" — for as long as it lasted. A model
   thinking for forty seconds and a run that has silently died look identical
   under that label, so the only honest thing a watcher can do is stare at it.

   The stream already carries the answer: turn_start, status, thinking_delta,
   tool_start/tool_end and text_delta say which step is live and since when.
   This file is the one place that turns them into a sentence and a clock, and
   every surface (chat, copilot panel, omnibar card, presence bubble, voice
   overlay, menu-bar spinner) reads it rather than inventing its own wording.

   `var`, not `let`: the bundle is one script and earlier files reach in here.

   Not applicable to the TUI — it has no repainting surface to drive. It gets
   the same information as printed lines (tool detail + step duration), from
   the same events; see `tui_app.py`. */
var ACT = {};              // conversation_id -> live record
var ACT_TICK = null;       // the ONE repaint interval for every waiting surface

/* Verbs for the calls that are actually slow enough to be waited on. Anything
   missing falls back to its own name with the underscores taken out — a tool
   named `generate_image` needs no table entry to read as "generate image". */
var ACT_VERB = {
  Read:'reading', Write:'writing', Edit:'editing', NotebookEdit:'editing',
  Bash:'running', Glob:'looking for files', Grep:'searching', Task:'delegating',
  WebFetch:'fetching', WebSearch:'searching the web', TodoWrite:'planning',
  run_command:'running', read_file:'reading', write_file:'writing',
  list_dir:'listing', search_files:'searching', fetch_url:'fetching',
  llm_generate:'asking another model', delegate:'delegating',
  create_app:'building the app', develop_agentos:'changing Bento',
  read_source:'reading its own source', run_python:'running Python', run_script:'running a script', save_script:'keeping a script',
  generate_image:'generating an image', generate_wallpaper:'painting a wallpaper',
  take_screenshot:'looking at the screen', remember:'remembering',
  recall:'searching its memory', kg_query:'searching what it knows',
  run_tests:'running the tests', schedule_task:'scheduling it',
  department_task:'asking a department', huddle:'talking it over', brief_item:'putting it in your Brief', web_search:'searching the web',
  browser_open:'opening a page', browser_read:'reading the page', browser_click:'pressing a button', browser_type:'typing',
  make_document:'writing the document', make_deck:'making the slides', make_sheet:'making the sheet', make_page:'drawing the page',
  show_scene:'drawing it', show_big:'drawing it', create_flow:'setting up a mission', find_tools:'looking for what can do this',
  goal_save:'keeping your goal', goal_update:'updating your goal', goal_status:'looking at your goals',
  mission_tell:'telling your mission', mission_status:'looking at your mission', work_on_goal:'setting it to work on the goal',
};

/* A step's name in words, with the tool's own name kept on it (data-tool) for the code that looks for one card. */
function actStep(name) {
  const w = ACT_VERB[name] || String(name).replace(/^mcp__[^_]+(?:_[^_]+)*__/, '').replace(/_/g, ' ').trim() || String(name);
  return w.charAt(0).toUpperCase() + w.slice(1);
}
function actStepHTML(name) { return `<span class="tname2" data-tool="${esc(name)}" title="${esc(name)}">${esc(actStep(name))}</span>` }

/* The argument that identifies a call, in a few words. The server sends this as
   `detail` on every tool_start; this mirror exists for events that predate it
   (a reconnect replaying an older server) so a surface never falls back to a
   bare tool name. Same shapes as `executors.tool_detail`. */
function actDetail(name, args) {
  args = args || {};
  const s = (...keys) => {
    for (const k of keys) {
      const v = args[k];
      if (typeof v === 'string' && v.trim()) return v.split(/\s+/).join(' ');
    }
    return '';
  };
  const base = p => String(p).split('/').filter(Boolean).pop() || p;
  const cut = (t, n) => t.length > n ? t.slice(0, n) + '…' : t;
  if (/^(Read|Write|Edit|NotebookEdit|read_file|write_file|list_dir|read_source)$/.test(name)) {
    const p = s('file_path', 'path', 'notebook_path'); return p ? base(p) : '';
  }
  if (name === 'Bash' || name === 'run_command') return cut(s('description', 'command'), 90);
  // an app asking the agent (appAgent / its ✦ assistant): what it asked, in its words
  if (name === 'appAgent') return cut('ask your agent: ' + s('prompt'), 110);
  // an app's appLLM / appChat: its card read "llm_generate {}" (the walk's screenshot)
  if (name === 'llm_generate') return cut('use the AI' + (s('prompt') ? ': ' + s('prompt') : ''), 110);
  // a schedule, in words: how often and what it will do
  if (name === 'schedule_task') {
    const every = args.schedule_type === 'interval' && args.interval_minutes ? 'every ' + args.interval_minutes + ' min'
      : args.schedule_type === 'daily' ? 'daily at ' + (args.at_time || '09:00')
      : args.schedule_type === 'weekdays' ? 'every weekday at ' + (args.at_time || '09:00')
      : args.schedule_type === 'weekly' ? 'weekly at ' + (args.at_time || '09:00')
      : args.schedule_type === 'once' ? (args.day || args.at_time ? 'once, ' + [args.day, args.at_time].filter(Boolean).join(' at ') : 'in ' + (args.delay_minutes || 0) + ' min') : s('schedule_type');
    return cut(every + ': ' + s('remind', 'prompt'), 120);
  }
  if (name === 'Glob' || name === 'Grep' || name === 'search_files') {
    const pat = s('pattern', 'query'), where = s('path', 'glob');
    return cut(pat + (where ? ' in ' + base(where) : ''), 90);
  }
  if (/^(WebFetch|WebSearch|fetch_url)$/.test(name)) {
    const u = s('url', 'query', 'prompt');
    try { return u.startsWith('http') ? new URL(u).hostname : cut(u, 90) } catch (e) { return cut(u, 90) }
  }
  // a step of a goal is said by its own words, never by the id it is kept under
  if (name === 'goal_update') {
    const x = ['done', 'answer', 'move', 'skip', 'add'].map(k => [k, [].concat(args[k] || [])[0]]).find(p => p[1]);
    const w = x && (typeof x[1] === 'string' ? x[1] : x[1].step || x[1].title || x[1].note || '');
    if (w && !/^#?[0-9a-f]{8,}$/.test(w)) return cut(String(w), 90);
  }
  for (const k in args) {
    const v = args[k];
    if (typeof v === 'string' && v.trim() && !/^#?[0-9a-f]{12,}$/.test(v.trim()) && v.length <= 90) return v.split(/\s+/).join(' ');
  }
  return '';
}

/* A tool call id inside a RegExp — ids come from the model's provider, so they
   are not ours to assume are word characters. */
function reEsc(s) { return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&') }

/* ---- the record: begin, move, end ---- */
function actBegin(cid) {
  const now = Date.now();
  // A reconnect mid-turn must not reset the clock to zero and claim the run
  // just started — keep whatever start we already had for this conversation.
  const prev = ACT[cid];
  ACT[cid] = {t0: prev ? prev.t0 : now, since: now, phase: 'start',
              name: '', detail: '', msg: '', step: 0};
  actSync();
  return ACT[cid];
}
function actMove(cid, phase, extra) {
  if (!cid) return null;
  const a = ACT[cid] || actBegin(cid);
  // Re-entering the same phase (delta after delta) must not restart its clock.
  // Moving on drops the server's last sentence with it: "starting Claude Code…"
  // left standing after the first tool call is worse than no sentence at all.
  if (a.phase !== phase) { a.phase = phase; a.since = Date.now(); a.msg = '' }
  Object.assign(a, extra || {});
  actSync();
  return a;
}
function actDone(cid) { delete ACT[cid]; actSync() }

/* ---- wording ---- */
function actDur(ms) {
  const s = Math.max(0, Math.round(ms / 1000));
  if (s < 60) return s + 's';
  const m = Math.floor(s / 60);
  return m < 60 ? m + 'm ' + (s % 60) + 's' : Math.floor(m / 60) + 'h ' + (m % 60) + 'm';
}
/* What it is doing, as a phrase — no clock, no agent name. */
function actText(cid) {
  const a = ACT[cid]; if (!a) return '';
  switch (a.phase) {
    case 'tool': {
      const verb = ACT_VERB[a.name] || String(a.name || 'tool').replace(/_/g, ' ');
      return a.detail ? verb + ' ' + a.detail : verb;
    }
    // what it is for, from the approval card (approvalcard.py), cut for a one-line row
    case 'approve': return a.goal ? 'waiting for you: ' + (a.goal.length > 64 ? a.goal.slice(0, 63) + '…' : a.goal)
                                  : 'waiting for you to approve ' + (a.name || 'something');
    case 'think':   return a.msg || 'thinking';
    case 'after':   return a.msg || 'reading the result';
    case 'write':   return 'writing the reply';
    case 'queued':  return a.msg || 'waiting its turn';
    default:        return a.msg || 'getting started';
  }
}
/* The clock: how long in THIS step, and how long the turn has taken. Both,
   because a 4s step inside a 6-minute turn and a 4s turn are not the same. */
function actClock(cid) {
  const a = ACT[cid]; if (!a) return '';
  const now = Date.now(), step = now - a.since, total = now - a.t0;
  const parts = [actDur(step)];
  if (total - step > 4000) parts.push(actDur(total) + ' total');
  if (a.step > 0) parts.unshift('step ' + a.step);
  return parts.join(' · ');
}
/* One line for the cramped surfaces (bubble, placeholder, tooltips). */
function actLine(cid) {
  if (!ACT[cid]) return '';
  const t = actText(cid);
  return t ? t + ' · ' + actDur(Date.now() - ACT[cid].since) : '';
}
/* Whichever turn a surface with no conversation of its own should speak for. */
function actAny() {
  if (typeof currentConv !== 'undefined' && currentConv && ACT[currentConv]) return currentConv;
  for (const k in ACT) return k;
  return '';
}

/* ---- one interval, every surface ----
   Ticking is per second because that is the resolution of the clock being
   shown; it runs only while something is actually running, and stops itself
   the moment nothing is. */
function actSync() {
  // A waiting row counts as live even with no record behind it yet: the gap
  // between pressing send and the server's first event is exactly the one that
  // used to show nothing. Both surfaces have such a row — the copilot mini-feed
  // (.mf-working) AND the Chat window's own #working row. Missing the latter is
  // why a Claude Code turn, which cold-starts silently for a minute or more
  // before its first event, sat frozen at "0s": the ticker had stopped itself.
  const live = Object.keys(ACT).length > 0
    || !!document.querySelector('.mf-working')
    || !!document.querySelector('#working');
  if (live && !ACT_TICK) ACT_TICK = setInterval(actTick, 1000);
  if (!live && ACT_TICK) { clearInterval(ACT_TICK); ACT_TICK = null }
  actTick();
}
function actTick() {
  // a turn waiting on a person: its "waiting for you to approve …" rows become doors
  // to the card (approvalReveal, 09-websocket.js) — see the click listener below
  const approving = Object.values(ACT).some(a => a.phase === 'approve');
  document.body.classList.toggle('act-approving', approving);
  // "Waiting for you to approve …" carries its own button: a line that happens to be
  // tappable is a door nobody finds (reported with the card nowhere in sight)
  document.querySelectorAll('#working, .mf-working').forEach(el => {
    let b = el.querySelector(':scope > .ap-review');
    const want = approving && typeof APPROVALS !== 'undefined' && Object.keys(APPROVALS).length > 0;
    if (want && !b) {
      b = document.createElement('button');
      b.className = 'ap-review pact'; b.type = 'button'; b.textContent = 'Review';
      b.onclick = e => { e.stopPropagation(); if (typeof approvalReveal === 'function') approvalReveal(); };
      el.appendChild(b);
    } else if (!want && b) b.remove();
  });
  actPaintTimers();
  if (typeof tickWorking === 'function') tickWorking();
  if (typeof mfPaint === 'function') mfPaint();
  if (typeof aiBubble === 'function') aiBubble();
  if (typeof omniPresence === 'function') omniPresence();
  // the voice overlay is a waiting surface too — it just has no feed to read
  if (typeof JARVIS !== 'undefined' && JARVIS.busy && JARVIS.phase === 'thinking') {
    const line = actLine(JARVIS.cid || actAny());
    const st = $('#j-status'); if (st && line) st.textContent = line;
    const jv = $('#js-voice'); if (jv && line) jv.textContent = line;
  }
}
/* A tool card that says "running" for four minutes is the gap this closes:
   every open call carries its own age, wherever it was drawn. */
function actPaintTimers() {
  document.querySelectorAll('.tstat.run[data-t0]').forEach(el => {
    el.textContent = 'running · ' + actDur(Date.now() - (+el.dataset.t0 || Date.now()));
  });
}

/* The waiting rows (Chat's #working, an app panel's .mf-working) say "waiting for you
   to approve …" — a question, so a tap on one shows the card to answer it, wherever
   the card was put. */
document.addEventListener('click', e => {
  if (!document.body.classList.contains('act-approving')) return;
  if (e.target.closest && e.target.closest('#working, .mf-working')
      && typeof approvalReveal === 'function') approvalReveal();
});
