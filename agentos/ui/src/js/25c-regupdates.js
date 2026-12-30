/* New versions on the Bento Registry, from both ends (appupdates.py, /api/store/registry/updates).

   The publisher: an app published from here that has changed since is offered as its next
   version, in the Store's Registry tab, in App Studio's bar and once as a toast. The offer
   only opens the publish card; the check, the review and Publish are still the person's.
   The installer: anything installed from the registry (an app, skill, tool, soul or agent)
   with a newer version gets a line, What
   changed (every version's notes since, and what it now asks for differently) and Update,
   which downloads it through the same checked door and shows the Import consent screen,
   into the same app so its data stays. Not now is remembered per version.

   GUI by drawing; the terminal face is `bento registry outdated|updates`, and SUI is this
   page. State lives in REGUPD (var: 26-studio reads it). */
var REGUPD = REGUPD || {outdated:[], updates:[], checked_at:0, error:'', open:{}, loaded:false, queue:[], qn:0};
var REGUPD_KIND = {app:'app', skill:'skill', tool:'tool', soul:'soul', agent:'agent', scene:'scene', town:'town', reel:'reel style'};

/* Update starts the checked download for that one thing. Update all puts every waiting update
   in a queue and opens them one after another: each still shows its own consent screen or
   text, and nothing is updated that the person didn't press for. */
function regUpdStart(u){
  if(!u) return;
  regGet({kind:u.kind||'app', slug:u.slug, name:u.name, update:true, ref:u.ref, source:u.source||''}, u.latest, (u.kind||'app')==='app'?u.app_name:'');
  regUpdQueuePaint();
  document.getElementById('reg-get')?.scrollIntoView({block:'nearest'});
}
function regUpdAll(){
  REGUPD.queue = (REGUPD.updates||[]).slice(); REGUPD.qn = REGUPD.queue.length;
  regUpdStart(REGUPD.queue.shift());
}
function regUpdDone(it){
  if(!it || !it.update) return;
  REGUPD.loaded = false; regUpdLoad();
  if(REGUPD.queue.length) setTimeout(()=>regUpdStart(REGUPD.queue.shift()), 300);
  else { REGUPD.qn = 0; regUpdQueuePaint() }
}
function regUpdSkip(){
  if(REGUPD.queue.length) regUpdStart(REGUPD.queue.shift());
  else { REGUPD.qn = 0; const g=document.getElementById('reg-get'); if(g) g.innerHTML=''; regUpdQueuePaint() }
}
function regUpdQueuePaint(){
  const get = document.getElementById('reg-get'); if(!get) return;
  let bar = document.getElementById('reg-upd-q');
  if(!REGUPD.qn){ if(bar) bar.remove(); return }
  if(!bar){ bar = document.createElement('div'); bar.id='reg-upd-q'; bar.className='reg-upd-q'; get.before(bar) }
  const at = REGUPD.qn - REGUPD.queue.length;
  bar.innerHTML = `<span>Updating ${at} of ${REGUPD.qn}. Each one shows what it may do before it changes anything.</span>
    <button class="reg-ghost" onclick="regUpdSkip()">${REGUPD.queue.length?'Skip this one':'Stop'}</button>`;
}

async function regUpdLoad(){
  let d; try{ d = await (await fetch('/api/store/registry/updates')).json() }catch(e){ return }
  if(!d || d.error && !d.updates) return;
  REGUPD.outdated = d.outdated||[]; REGUPD.updates = d.updates||[];
  REGUPD.checked_at = d.checked_at||0; REGUPD.error = d.error||''; REGUPD.loaded = true;
  regUpdPaint();
  if(typeof studioActions==='function' && document.getElementById('st-actions')) studioActions();
  const line = document.getElementById('store-upd-line'); if(line) line.outerHTML = regUpdStoreLine();
}

/* Said once, then only listed: the server marks what it handed over. */
async function regUpdNews(){
  let d; try{ d = await (await fetch('/api/store/registry/news')).json() }catch(e){ return }
  (d.updates||[]).forEach(u=>toast(`${u.name} ${u.latest} is out`+(u.first?`: ${u.first}`:''),
    {label:'What changed', go:()=>regUpdOpen(u.ref), ms:9000}));
  (d.outdated||[]).forEach(o=>toast(o.fork?`You changed ${o.name}. Publish your version to the registry?`:`${o.name} has changed since you ${o.installed?'installed':'published'} ${o.published}`,
    {label:o.fork?'Publish your version':'Publish '+o.suggest, go:()=>regPublishFrom('app', o.app_id), ms:9000}));
}

function regUpdOpen(ref){
  REGUPD.open[ref] = true;
  if(typeof STORE_TAB!=='undefined') STORE_TAB = 'registry';
  openApp('store'); refreshApp('store');
  setTimeout(()=>{ const el=document.querySelector(`[data-upd-ref="${CSS.escape(ref)}"]`); if(el) el.scrollIntoView({block:'nearest'}) }, 400);
}

function regUpdNewer(a, b){
  const k = v=>String(v||'').split('.').map(n=>parseInt(n,10)||0).concat([0,0,0]).slice(0,3);
  const x=k(a), y=k(b);
  for(let i=0;i<3;i++){ if(x[i]!==y[i]) return x[i]>y[i] }
  return false;
}

/* The Store's Apps tab says it in one line, with the door. */
function regUpdStoreLine(){
  const n = REGUPD.updates.length;
  if(!n) return '<span id="store-upd-line" hidden></span>';
  return `<div id="store-upd-line" class="reg-upd-line"><span>${n===1?`${esc(REGUPD.updates[0].name)} has a new version on the Bento Registry.`
    :`${n} things you installed have new versions on the Bento Registry.`}</span>
    <button class="endbtn" onclick="regUpdOpen('${jsq(REGUPD.updates[0].ref)}')">See what changed</button></div>`;
}

/* App Studio's bar: Publish 1.2.0, when the open app changed since it was published. */
function regUpdStudioBtn(aid){
  const o = (REGUPD.outdated||[]).find(x=>x.app_id===aid);
  if(!o) return '';
  // somebody else's listing can't take your change; it goes out as a listing of your own
  if(o.fork) return `<button class="pact reg-upd-studio" onclick="regPublishFrom('app','${jsq(aid)}')"
    title="From ${esc(o.from)}'s listing (${esc(o.published)}). Only ${esc(o.from)} can update that one, so your changed version goes out under your name. It's checked and reviewed first.">⇪ Publish your version</button>`;
  return `<button class="pact reg-upd-studio" onclick="regPublishFrom('app','${jsq(aid)}')"
    title="${o.installed?'Installed':'Published'} as ${esc(o.published)}. You've changed it since. It's checked and reviewed again before anything is sent.">⇪ Publish ${esc(o.suggest)}</button>`;
}

function regUpdPaint(){
  const el = document.getElementById('reg-upd'); if(!el) return;
  if(!REGUPD.loaded){ regUpdLoad(); return }
  const ups = REGUPD.updates||[], outs = REGUPD.outdated||[];
  const when = REGUPD.checked_at ? new Date(REGUPD.checked_at*1000).toLocaleString(undefined,{day:'numeric',month:'short',hour:'2-digit',minute:'2-digit'}) : '';
  const upRow = u=>{
    const open = !!REGUPD.open[u.ref];
    return `<div class="reg-upd-row" data-upd-ref="${esc(u.ref)}">
      <div class="reg-upd-t"><b>${esc(u.name)} ${esc(u.latest)} is out <span class="reg-kind">${esc(REGUPD_KIND[u.kind||'app']||'')}</span></b>
        <span>You have ${esc(u.installed)}${u.publisher?`, by ${esc(u.publisher)}`:''}${u.source_name?`, from ${esc(u.source_name)}`:''}.${u.first?` ${esc(u.first)}`:''}</span></div>
      <div class="reg-upd-acts">
        <button class="reg-ghost" data-upd-what="${esc(u.ref)}" aria-expanded="${open}">${open?'Hide changes':'What changed'}</button>
        <button class="reg-ghost" data-upd-no="${esc(u.ref)}">Not now</button>
        <button class="pact" data-upd-go="${esc(u.ref)}">Update</button></div>
      ${open?`<div class="reg-upd-more">
        ${(u.versions||[]).map(v=>`<div class="reg-upd-v"><b>${esc(v.version)}</b><span class="mut">${esc(v.at||'')}</span>
          <div class="reg-upd-notes">${esc(v.notes||'No notes were given.')}</div></div>`).join('')}
        ${(u.changes||[]).length?`<div class="reg-changes"><b>What it asks for differently</b>
          <ul>${u.changes.map(c=>`<li class="${c.startsWith('new:')?'up':'down'}">${esc(c)}</li>`).join('')}</ul></div>`
          :'<p class="sub mut">It asks for nothing it didn’t ask for before.</p>'}
        <p class="sub mut">Update checks the file here and shows what it may do before anything changes.${(u.kind||'app')==='app'?' Your app’s data stays.':''}</p>
      </div>`:''}
    </div>`;
  };
  const outRow = o=>o.fork?`<div class="reg-upd-row">
      <div class="reg-upd-t"><b>${esc(o.name)} has changed since you installed ${esc(o.published)}</b>
        <span>It came from ${esc(o.from)}, and only they can update their listing. ${pInfo('Your version goes out under your name as '+o.slug+', starting at 1.0.0. You can change the address before you publish.')}</span></div>
      <div class="reg-upd-acts"><button class="pact" onclick="regPublishFrom('app','${jsq(o.app_id)}')">Publish your version</button></div>
    </div>`:`<div class="reg-upd-row">
      <div class="reg-upd-t"><b>${esc(o.name)} has changed since ${esc(o.published)}</b>
        <span>${o.since.length?esc(o.since.slice(-2).join(' · ')):'Saved again since you published it.'} ${pInfo('Suggested '+o.suggest+': '+o.why+'. Your AI drafts the notes when you check it, and you can change both.')}</span></div>
      <div class="reg-upd-acts"><button class="pact" onclick="regPublishFrom('app','${jsq(o.app_id)}')">Publish ${esc(o.suggest)} to the Bento Registry</button></div>
    </div>`;
  if(!ups.length && !outs.length){
    el.innerHTML = `<div class="reg-upd-none"><span class="mut">${REGUPD.error?'The registry didn’t answer the last look for updates. It tries again later.'
      :'Everything you installed from the registry is up to date'+(when?` (looked ${esc(when)})`:'')+'.'}</span>
      <button class="reg-link" id="reg-upd-check">Look now</button></div>`;
  } else {
    el.innerHTML = (ups.length?`<section class="reg-upd-box"><div class="reg-upd-h"><h3>Updates for what you installed</h3>
        ${ups.length>1?`<button class="pact" id="reg-upd-all">Update all ${ups.length}</button>`:''}</div>${ups.map(upRow).join('')}</section>`:'')
      + (outs.length?`<section class="reg-upd-box"><h3>Ready to publish again</h3>${outs.map(outRow).join('')}</section>`:'')
      + `<div class="reg-upd-none"><span class="mut">${when?`Looked ${esc(when)}.`:''}</span><button class="reg-link" id="reg-upd-check">Look now</button></div>`;
  }
  const chk = el.querySelector('#reg-upd-check');
  if(chk) chk.onclick = async()=>{ chk.disabled=true; chk.textContent='Looking…';
    try{ await fetch('/api/store/registry/updates/check',{method:'POST'}) }catch(e){}
    REGUPD.loaded=false; regUpdLoad() };
  el.querySelectorAll('[data-upd-what]').forEach(b=>b.onclick=()=>{ const r=b.dataset.updWhat; REGUPD.open[r]=!REGUPD.open[r]; regUpdPaint() });
  el.querySelectorAll('[data-upd-no]').forEach(b=>b.onclick=async()=>{
    const u = ups.find(x=>x.ref===b.dataset.updNo); if(!u) return;
    await fetch('/api/store/registry/updates/dismiss',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ref:u.ref,version:u.latest})});
    toast(`${u.name} ${u.latest} won’t be offered again. A later version will.`); REGUPD.loaded=false; regUpdLoad() });
  el.querySelectorAll('[data-upd-go]').forEach(b=>b.onclick=()=>{
    REGUPD.queue = []; REGUPD.qn = 0; regUpdStart(ups.find(x=>x.ref===b.dataset.updGo));
  });
  const all = el.querySelector('#reg-upd-all'); if(all) all.onclick = regUpdAll;
}

/* The publish card for an app published from here: the suggested version, and notes your AI drafts. */
function regUpdNext(rep){
  const o = rep.offer;
  let v = rep.latest ? regBump(rep.latest) : '1.0.0';
  if(o && o.suggest && (!rep.latest || regUpdNewer(o.suggest, rep.latest))) v = o.suggest;
  return v;
}
function regUpdNotesStart(rep){ return '' }
async function regUpdNotesDraft(rep){
  const o = rep.offer, ta = document.getElementById('rp-notes'); if(!o || !ta) return;
  const by = document.createElement('p'); by.className = 'sub mut reg-upd-by'; by.id = 'rp-notes-by';
  const lab = ta.closest('label'); if(lab) lab.after(by);
  const go = async()=>{
    ta.placeholder = 'Your AI is writing what changed since '+o.published+'…';
    by.textContent = `Suggested ${regUpdNext(rep)}: ${o.why}. Drafting the notes from your version notes and what changed…`;
    const r = await regCall('outdated/'+encodeURIComponent(o.app_id)+'/notes', {});
    if(!ta.isConnected) return;
    if(ta.value.trim()){ by.textContent = `Suggested ${regUpdNext(rep)}: ${o.why}.`; return }   // the person wrote their own
    if(r.error){ if(r.fallback) ta.value = r.fallback; by.textContent = `Suggested ${regUpdNext(rep)}: ${o.why}. No AI answered (${r.error}), so these are your version notes.`; }
    else { ta.value = r.text; by.textContent = `Suggested ${regUpdNext(rep)}: ${o.why}. Drafted by ${r.by||'your AI'}. Read it and change what you like.` }
    const again = document.createElement('button'); again.className='reg-link'; again.textContent='✦ Draft again';
    again.onclick = e=>{ e.preventDefault(); ta.value=''; again.remove(); go() }; by.append(' ', again);
  };
  go();
}

/* A little after the page opens, and whenever the server says something moved. */
setTimeout(()=>{ regUpdLoad().then(regUpdNews) }, 8000);
