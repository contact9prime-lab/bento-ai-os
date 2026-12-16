/* ================= an app's window knows its version =================
   Asked for with a trading app's side panel: "it needs to edit the application with the
   newer version", "an option to publish this version to the registry", "if a new version
   is in the registry ask for pulling and merging, the merging taken care of by AI, or an
   option of rolling back".

   - A saved version reaches the window that shows the app: the panel's own edit, a build in
     App Studio, a roll back or a merge. The frame loads the new version and a line under the
     title says which it is, with Undo (the version before) and Publish.
   - The title bar's version button opens the menu: publish this version, roll back to any of
     the last twelve, open App Studio. A registry update for the app and a merge waiting in its
     panel are at the top of it, and the registry update is also a line in the window.
   - Pull and merge is the registry's checked download and the Import consent screen, like any
     update, with `merge` on: the server keeps the person's changes (appmerge.py). A clean
     merge is saved at once; one with conflicts is asked of the app's side panel, which is the
     AI that merges it. Every step is a saved version, so roll back is one tap.

   TUI: `bento studio versions|rollback APP`, `bento registry updates`. SUI: identical, a page.
   State is var (loadUserApps, earlier in the bundle, calls into it). */
var APPVER = APPVER || {v:{}, rel:{}, t:{}};

function appVerAid(w){ return w && String(w.id||'').startsWith('ua_') ? w.id.slice(3) : '' }

/* The frame's surroundings: a line for what changed, drawn above the app. */
function appVerMount(body, w){
  const aid = appVerAid(w); if(!aid || !body) return;
  if(!body.querySelector('.ua-bar')){
    const bar = document.createElement('div'); bar.className = 'ua-bar'; bar.hidden = true;
    bar.setAttribute('role','status');
    body.insertBefore(bar, body.firstChild);
  }
  appVerLoad(aid);
}

async function appVerLoad(aid){
  let d; try{ const r = await fetch('/api/apps/'+aid+'/release'); if(!r.ok) return; d = await r.json() }catch(e){ return }
  APPVER.rel[aid] = d;
  const top = (d.versions||[])[0];
  if(top && APPVER.v[aid] === undefined) APPVER.v[aid] = top.version;
  appVerPaint(aid);
}

/* After `apps` (a version saved anywhere): an open window whose app moved on loads it. */
async function appVerCheckAll(){
  const ids = new Set(); WM.wins.forEach(w=>{ const a = appVerAid(w); if(a) ids.add(a) });
  for(const aid of ids){
    let d; try{ const r = await fetch('/api/apps/'+aid+'/release'); if(!r.ok) continue; d = await r.json() }catch(e){ continue }
    const had = APPVER.v[aid], top = (d.versions||[])[0];
    APPVER.rel[aid] = d;
    if(top) APPVER.v[aid] = top.version;
    if(top && had !== undefined && top.version !== had) appVerReload(aid, top, (d.versions||[])[1]);
    else appVerPaint(aid);
  }
}

function appVerFrames(aid){
  return [...document.querySelectorAll(`.win iframe[src^="/api/apps/${CSS.escape(aid)}/page"]`)];
}

function appVerReload(aid, top, prev){
  // the attribute as written: `f.src = f.src` wrote the absolute address back, and every lookup of an
  // app's frame by "/api/apps/<id>/page" (this one, app_data's) stopped finding it after one reload
  appVerFrames(aid).forEach(f=>{ f.setAttribute('src', f.getAttribute('src')) });
  appVerSay(aid, {kind:'saved', top, prev});
  appVerPaint(aid);
}

function appVerNote(v){
  const n = String((v && v.note) || '').replace(/^in Chat: /,'');
  return n.length > 90 ? n.slice(0, 88).replace(/\s+\S*$/,'') + '…' : n;
}

/* The line in the window. One message at a time: a new version, or a registry update. */
function appVerSay(aid, msg){
  APPVER.msg = APPVER.msg || {};
  APPVER.msg[aid] = msg;
  clearTimeout(APPVER.t[aid]);
  if(msg && msg.kind === 'saved') APPVER.t[aid] = setTimeout(()=>{ if(APPVER.msg[aid] === msg){ APPVER.msg[aid] = null; appVerPaint(aid) } }, 15000);
  appVerPaint(aid);
}

function appVerPaint(aid){
  const d = APPVER.rel[aid] || {};
  const top = (d.versions||[])[0];
  winsOf('ua_'+aid).forEach(w=>{
    const btn = w.el.querySelector('.ver-btn');
    if(btn){
      btn.textContent = top ? 'v'+top.version : 'v…';
      const waits = !!(d.update || d.merge);
      btn.classList.toggle('ver-news', waits);
      btn.title = top ? `Version ${top.version}${waits?' · a registry update is waiting':''}. Publish, roll back or update`
                      : 'Versions';
    }
    const bar = w.el.querySelector('.ua-bar'); if(!bar) return;
    const msg = (APPVER.msg||{})[aid];
    bar.textContent = '';
    if(msg && msg.kind === 'saved'){
      appVerLine(bar, `Now version ${msg.top.version}`, appVerNote(msg.top), [
        msg.prev ? ['Undo', ()=>appVerRollback(aid, msg.prev.version, true)] : null,
        ['Publish', ()=>regPublishFrom('app', aid)],
      ], ()=>{ APPVER.msg[aid] = null; appVerPaint(aid) });
    } else if(d.merge){
      appVerLine(bar, `Registry ${d.merge.version} is waiting to be merged`, 'with your changes, in the side panel', [
        ['Merge now', ()=>appVerMergeAsk(aid)]], null);
    } else if((d.pending||[]).some(p=>p.state!=='ok'||!p.granted) && !appVerHidden(aid, 'deps')){
      const p = d.pending.find(x=>x.state!=='ok'||!x.granted);
      const fix = typeof studioDepFix==='function' ? studioDepFix(aid, p) : null;
      appVerLine(bar, `Waiting on ${p.name}`, p.words, [
        fix ? [fix[0], fix[1], true] : null,
        ['See what it needs', ()=>{ STUDIO.sel = aid; STUDIO.tab = 'perms'; openApp('studio'); refreshApp('studio') }],
      ], ()=>{ appVerHide(aid, 'deps'); appVerPaint(aid) });
    } else if(d.review){
      appVerLine(bar, 'This version asks for something new', 'its permissions wait for you', [
        ['Review', ()=>studioDepGrant(aid), true]], null);
    } else if(d.update && !appVerHidden(aid, d.update.latest)){
      const changed = !!d.outdated;
      appVerLine(bar, `${d.update.name||'This app'} ${d.update.latest} is on the registry`,
        changed ? 'Your changes are kept: the AI merges them in' : (d.update.first||''), [
        ['What changed', ()=>regUpdOpen(d.update.ref)],
        ['Not now', ()=>{ appVerHide(aid, d.update.latest); appVerPaint(aid) }],
        [changed ? 'Pull and merge' : 'Update', ()=>appVerPull(aid), true],
      ], null);
    }
    bar.hidden = !bar.firstChild;
  });
}

function appVerLine(bar, strong, sub, acts, close){
  const t = document.createElement('span'); t.className = 'ua-bar-t';
  const b = document.createElement('b'); b.textContent = strong; t.appendChild(b);
  if(sub){ const s = document.createElement('span'); s.textContent = ' · ' + sub; t.appendChild(s) }
  bar.appendChild(t);
  const a = document.createElement('span'); a.className = 'ua-bar-a';
  (acts||[]).filter(Boolean).forEach(([label, go, main])=>{
    const x = document.createElement('button'); x.className = main ? 'pact' : 'reg-ghost'; x.textContent = label;
    x.onclick = e=>{ e.stopPropagation(); go() }; a.appendChild(x);
  });
  if(close){ const x = document.createElement('button'); x.className = 'ua-bar-x'; x.textContent = '✕';
    x.title = 'Hide'; x.setAttribute('aria-label','Hide'); x.onclick = close; a.appendChild(x) }
  bar.appendChild(a);
}

/* "Not now" for an update is per version and per browser; the Store's own Not now is the server's. */
function appVerHidden(aid, v){ try{ return localStorage.getItem('appver.no.'+aid) === String(v) }catch(e){ return false } }
function appVerHide(aid, v){ try{ localStorage.setItem('appver.no.'+aid, String(v)) }catch(e){} }

async function appVerRollback(aid, version, quiet){
  if(!quiet){
    const a = (USERAPPS||[]).find(x=>x.id===aid);
    if(!await osConfirm(`Roll ${a?a.name:'this app'} back to version ${version}?`,
      'It is saved as a new version, so you can come back to this one the same way. Its data stays.',
      {confirmText:'Roll back'})) return;
  }
  let r; try{ r = await fetch(`/api/apps/${aid}/versions/${version}/restore`, {method:'POST'}) }catch(e){}
  const d = r ? await r.json().catch(()=>({})) : {};
  if(!d.ok) return toast('could not roll it back', {kind:'err'});
  toast(`back to what version ${version} was`);
}

/* The registry's newer version, through the checked download and the consent screen, merged
   with the person's changes on the server. */
async function appVerPull(aid){
  const d = APPVER.rel[aid] || {}, u = d.update; if(!u) return;
  const w = winsOf('ua_'+aid)[0];
  const bar = w && w.el.querySelector('.ua-bar');
  const out = document.createElement('div'); out.className = 'ua-get';
  if(bar){ bar.textContent = ''; bar.appendChild(out); bar.hidden = false }
  await regGet({kind:'app', slug:u.slug, name:u.name, update:true, ref:u.ref, source:u.source||''}, u.latest,
    u.app_name, {out, merge:true, done:dd=>appVerPulled(aid, dd)});
}

function appVerPulled(aid, dd){
  const m = (dd && dd.merge) || null;
  if(!m){ toast('updated'); appVerLoad(aid); return }
  if(m.state === 'merged'){
    toast(`Merged registry ${m.version} with your changes`, {label:'Roll back', go:()=>appVerRollback(aid, m.yours_v), ms:10000});
    appVerLoad(aid); return;
  }
  // both changed the same lines: the app's side panel finishes it, and says what it kept
  appVerLoad(aid);
  copilotAsk('ua_'+aid, m.prompt, {merge:1});
}

async function appVerMergeAsk(aid){
  const d = APPVER.rel[aid] || {}, a = (USERAPPS||[]).find(x=>x.id===aid);
  const v = (d.merge && d.merge.version) || 'the new version';
  copilotAsk('ua_'+aid, `Merge ${a?a.name:'this app'} ${v} from the registry with my changes. Keep what I changed and bring in what's new, then save the app.`, {merge:1});
}

/* The title bar's version button: everything about this app's versions in one place. */
function appVerMenu(w, btn){
  const aid = appVerAid(w); if(!aid) return;
  let m = document.getElementById('appver-pop');
  if(!m){ m = document.createElement('div'); m.id = 'appver-pop'; m.className = 'appver-pop'; m.setAttribute('role','menu'); document.body.appendChild(m) }
  if(m.classList.contains('show') && m.dataset.aid === aid){ popClose(m); return }
  m.dataset.aid = aid;
  const d = APPVER.rel[aid] || {}, vs = d.versions || [], top = vs[0];
  const when = t=>new Date(t*1000).toLocaleString(undefined,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'});
  m.textContent = '';
  const head = document.createElement('div'); head.className = 'appver-h';
  head.textContent = top ? `Version ${top.version}` : 'Versions';
  if(d.listing){ const s = document.createElement('span');
    s.textContent = d.listing.installed ? ` · from the registry, ${d.listing.version}${d.listing.publisher?' by '+d.listing.publisher:''}`
                                        : ` · published as ${d.listing.version}`; head.appendChild(s) }
  m.appendChild(head);
  const item = (label, sub, go, cls)=>{ const b = document.createElement('button'); b.className = 'appver-i'+(cls?' '+cls:'');
    b.setAttribute('role','menuitem');
    const t = document.createElement('span'); t.textContent = label; b.appendChild(t);
    if(sub){ const s = document.createElement('small'); s.textContent = sub; b.appendChild(s) }
    b.onclick = ()=>{ popClose(m); go() }; m.appendChild(b); return b };
  if(d.merge) item(`Merge registry ${d.merge.version} with your changes`, 'The AI finishes it in the side panel', ()=>appVerMergeAsk(aid), 'appver-news');
  else if(d.update) item(`${d.outdated?'Pull and merge':'Update to'} ${d.update.latest}`,
    d.outdated ? 'Your changes are kept. You see what it may do first' : 'You see what it may do first', ()=>appVerPull(aid), 'appver-news');
  item(d.outdated && !d.outdated.fork ? `Publish this version as ${d.outdated.suggest}` : (d.outdated && d.outdated.fork ? 'Publish your version' : 'Publish this version'),
    d.listing && !d.outdated ? 'This version is the one on the registry' : 'To the Bento Registry. It is checked first',
    ()=>regPublishFrom('app', aid));
  if(vs.length > 1){
    const h = document.createElement('div'); h.className = 'appver-sub'; h.textContent = 'Roll back to'; m.appendChild(h);
    vs.slice(1, 12).forEach(v=>item(`Version ${v.version}`, `${when(v.created_at)}${appVerNote(v)?' · '+appVerNote(v):''}`,
      ()=>appVerRollback(aid, v.version)));
  }
  item('Open in App Studio', '', ()=>{ STUDIO.sel = aid; openApp('studio'); refreshApp('studio') });
  const r = btn.getBoundingClientRect();
  m.style.top = Math.round(r.bottom + 6) + 'px';
  m.style.left = Math.round(Math.max(8, Math.min(r.right - 300, innerWidth - 308))) + 'px';
  popOpen(m, {anchor:btn});
  appVerLoad(aid);     // fresh for next time: a check may have found an update meanwhile
}
