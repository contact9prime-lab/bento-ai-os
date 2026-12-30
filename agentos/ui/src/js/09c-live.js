/* Every open window that shows what changed repaints (agentos/livetopics.py is the server half).

   Reported as "when I run something or build a new app and the registry was already open, it doesn't
   refresh: A is updated, B doesn't update, and I have to refresh". The server names what a write or an
   agent's tool changed as topics; LIVE_APPS is the one table of which apps show each topic. The older
   events (apps, skills, fabric_defs…) are read as topics too (LIVE_EVENTS), so a change the server
   broadcasts its own way reaches the same windows.

   Four rules keep a repaint from getting in the way:
   - the window you're working in is left alone for a moment after you used it (LIVE_OWN_MS): it made
     the change and repaints itself. It is painted once more after that moment, for what came from elsewhere;
   - a window you're typing in waits until you leave the field;
   - the scroll position of everything inside the window comes back after the repaint;
   - a window repainted more than LIVE_MAX times in LIVE_SPAN_MS stops listening for a while (liveGuard),
     so a render that writes something can never repaint itself for ever.
   GUI and SUI (the same page). The terminal reads fresh every time and has nothing to repaint.
   State is LIVE (var: the socket handler in 09 calls in here). */
var LIVE_APPS = {
  apps: ['studio', 'store', 'apps', 'permissions'],
  registry: ['store', 'studio'],
  skills: ['skills', 'store', 'settings'],
  mcp: ['mcp', 'store', 'settings', 'goals'],
  agents: ['settings', 'office', 'jobs', 'profile'],
  missions: ['jobs', 'office', 'brief', 'goals'],
  permissions: ['permissions', 'settings', 'oversight'],
  company: ['office', 'settings', 'jobs'],
  knowledge: ['profile', 'office'],
  files: ['files', 'gallery', 'timeline'],
  brief: ['brief'],
  train: ['train'],
  projects: ['projects'],
  goals: ['goals', 'brief', 'jobs'],
  oversight: ['oversight'],
  stage: ['stage'],
  devices: ['devices', 'settings'],
  users: ['users', 'settings'],
  channels: ['telegram', 'settings'],
  models: ['models', 'settings'],
  spaces: ['spaces'],
  themes: ['themes', 'personalize'],
  settings: ['settings', 'syssettings'],
};
/* the server's older events, read as the topics they are */
var LIVE_EVENTS = {
  apps: ['apps'], skills: ['skills'], fabric_defs: ['missions'], grants: ['permissions'],
  knowledge_update: ['knowledge'], files: ['files'], models: ['models'], themes: ['themes'],
  office: ['company'], brief: ['brief'], assets_update: ['files'], spaces_update: ['spaces'],
  quarantine: ['permissions'], automations: ['missions'],
};
var LIVE_OWN_MS = 2500, LIVE_WAIT_MS = 250, LIVE_MAX = 6, LIVE_SPAN_MS = 20000, LIVE_REST_MS = 30000, LIVE_HOLD_MS = 2000;
var LIVE = LIVE || {timer: 0, apps: new Set(), touched: new WeakMap(), seen: new WeakMap(), rest: new WeakMap(), armed: false};

function liveArm(){
  if(LIVE.armed) return; LIVE.armed = true;
  // which window a person is working in, and when
  const mark = e => { const w = e.target && e.target.closest && e.target.closest('.win'); if(w) LIVE.touched.set(w, Date.now()) };
  document.addEventListener('pointerdown', mark, true);
  document.addEventListener('keydown', mark, true);
}

function liveChanged(topics){
  liveArm();
  // today's step stands outside its app too: Home, the phone, an empty chat
  if((topics || []).includes('goals') && typeof goalsList === 'function') goalsList(true).then(goalsElsewhere);
  // and what waits: answered on one screen, the count on the others goes down now, not at the next half minute
  if((topics || []).includes('brief')){ if(typeof phoneNews === 'function') phoneNews(true); if(typeof homeNews === 'function') homeNews() }
  (topics || []).forEach(t => (LIVE_APPS[t] || []).forEach(a => LIVE.apps.add(a)));
  if(!LIVE.apps.size) return;
  clearTimeout(LIVE.timer);
  LIVE.timer = setTimeout(liveFlush, LIVE_WAIT_MS);
}

function liveFlush(){
  const ids = [...LIVE.apps]; LIVE.apps.clear();
  const seen = new Set();
  ids.forEach(id => {
    const f = (typeof APP_FOLD !== 'undefined') && APP_FOLD[id];
    if(f && typeof foldTab === 'function' && foldTab(f.host) !== f.tab) return;
    const host = f ? f.host : ((typeof APP_ALIAS !== 'undefined' && APP_ALIAS[id]) || id);
    if(typeof winsOf !== 'function') return;
    winsOf(host).forEach(w => { if(!seen.has(w)){ seen.add(w); liveRepaint(w) } });
  });
}

/* Too many repaints too fast is a loop, not news: stop for LIVE_REST_MS and say so in the console. */
function liveGuard(w, redo){
  const now = Date.now(), rest = LIVE.rest.get(w) || 0;
  if(rest > now){ liveOwed(w, rest - now, redo); return false }
  const times = (LIVE.seen.get(w) || []).filter(t => now - t < LIVE_SPAN_MS);
  times.push(now); LIVE.seen.set(w, times);
  if(times.length > LIVE_MAX){
    LIVE.rest.set(w, now + LIVE_REST_MS);
    console.warn('live refresh: '+(w.id||'a window')+' repainted '+times.length+' times in '+(LIVE_SPAN_MS/1000)+' s; resting');
    liveOwed(w, LIVE_REST_MS, redo);
    return false;
  }
  return true;
}
/* News that arrived while a window rested is owed to it: ONE repaint when the rest ends. Without it a
   window that stopped listening during a burst stayed on whatever the burst's middle looked like
   (found live: MCP Servers read "waiting for your answer" for a server that had been ended). */
function liveOwed(w, ms, redo){
  if(typeof redo !== 'function') return;
  LIVE.owed = LIVE.owed || new WeakMap();
  if(LIVE.owed.get(w)) return;
  LIVE.owed.set(w, setTimeout(() => { LIVE.owed.delete(w); LIVE.seen.set(w, []); redo() }, ms + 60));
}

function liveRepaint(w){
  const el = w.el, body = el && el.querySelector('.wbody');
  if(!body || !w.app || typeof w.app.render !== 'function' || !el.isConnected) return;
  // a card somebody opened and is reading (data-hold) is not drawn away under them: what is owed waits until it is closed
  if([...body.querySelectorAll('[data-hold]')].some(n => n.childElementCount)){
    LIVE.held = LIVE.held || new WeakMap();
    if(!LIVE.held.get(w)) LIVE.held.set(w, setTimeout(() => { LIVE.held.delete(w); liveRepaint(w) }, LIVE_HOLD_MS));
    return;
  }
  const own = LIVE_OWN_MS - (Date.now() - (LIVE.touched.get(el) || 0));   // the window you're using: it made the change, and
  if(own > 0){                                                          // what somebody else made meanwhile is shown a moment later
    LIVE.later = LIVE.later || new WeakMap();
    if(!LIVE.later.get(w)) LIVE.later.set(w, setTimeout(() => { LIVE.later.delete(w); liveRepaint(w) }, own + 60));
    return;
  }
  const a = document.activeElement;
  // a cursor resting in a page's own chat holds nothing back: that page keeps the chat and its cursor itself (kChatBusy)
  if(a && el.contains(a) && !a.closest('.k-chat') && (/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName) || a.isContentEditable)){
    // typing here: repaint once you leave the field
    a.addEventListener('focusout', () => setTimeout(() => liveRepaint(w), 50), {once: true});
    return;
  }
  if(typeof kHeld === 'function' && kHeld(w, () => liveRepaint(w))) return;   // a press in progress lands first
  if(!liveGuard(el, () => liveRepaint(w))) return;
  const back = liveKeepScroll(body);
  Promise.resolve().then(() => w.app.render(body, w)).then(back, back);
}

/* Every scrolled element inside `body`, found again after the repaint by the same path of child
   positions (or its id), and put back where it was. */
function liveKeepScroll(body){
  const kept = [];
  const path = n => { const p = []; while(n && n !== body){ const par = n.parentElement; if(!par) return null;
    p.unshift([...par.children].indexOf(n)); n = par } return p };
  body.querySelectorAll('*').forEach(n => { if(n.scrollTop > 0 || n.scrollLeft > 0) kept.push({id: n.id, p: path(n), t: n.scrollTop, l: n.scrollLeft}) });
  if(body.scrollTop > 0) kept.push({self: true, t: body.scrollTop, l: body.scrollLeft});
  return () => kept.forEach(k => {
    let n = k.self ? body : (k.id ? body.querySelector('#'+CSS.escape(k.id)) : null);
    if(!n && k.p){ n = body; for(const i of k.p){ n = n && n.children[i] } }
    if(n){ n.scrollTop = k.t; n.scrollLeft = k.l }
  });
}
