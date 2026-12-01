/* App Studio and the Bento Registry.

   Asked for as "App Studio and the app builder should see if there are apps available, free, or
   build, and App Studio should have an option to open and search the registry". Three doors:
   - ◈ Registry in the Studio's header opens the Store's Registry tab on apps;
   - with no app picked, the Preview pane (empty until something is built) lists ready-made apps
     under a search box, and the New app screen points there (on a phone, Preview is its own pane);
   - a NEW build first asks the registry what it already has for the words typed
     (/api/store/registry/similar, registryhub.similar) and offers those before building.
     "Build my own" goes ahead; an unreachable registry never holds a build up.
   Get is the Store's own regGet: downloaded, checked here, then the Import consent screen.
   Nothing here installs anything by itself.

   GUI only by drawing (SUI is this same page). The terminal has `bento registry search`
   and `bento registry get app/<name>`; a chat's agent checks with registry_search
   (registryhub.REGISTRY_FIRST). State is STREG (var: 26-studio.js calls in here). */
var STREG = STREG || {q:'', t:0};

function studioRegistry(){
  if(typeof REG!=='undefined'){ REG.kind='app'; REG.q=STREG.q||'' }
  if(typeof STORE_TAB!=='undefined') STORE_TAB='registry';
  openApp('store'); refreshApp('store');
}

function studioRegFind(){
  if(typeof studioPane==='function') studioPane('preview');
  const q=$('#st-regq'); if(q) q.focus();
}

function studioRegHTML(){
  return `<div class="streg">
    <div class="streg-h"><b>Ready-made apps</b>
      <span>Free apps people shared in the Bento Registry. Each is checked again here before it installs.</span></div>
    <label class="streg-q"><svg aria-hidden="true" viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
      <input id="st-regq" type="search" placeholder="Search apps in the registry" value="${esc(STREG.q)}" aria-label="Search apps in the Bento Registry"></label>
    <div id="st-reglist" class="streg-list"><p class="mut">Looking in the registry…</p></div>
    <div id="st-regget" class="streg-get"></div>
    <button class="reg-link" onclick="studioRegistry()">Open the Registry in the Store ›</button>
  </div>`;
}

function studioRegWire(){
  const q=$('#st-regq'); if(!q) return;
  q.oninput=()=>{ clearTimeout(STREG.t); STREG.t=setTimeout(()=>{ STREG.q=q.value.trim(); studioRegSearch() },300) };
  studioRegSearch();
}

async function studioRegSearch(){
  const box=$('#st-reglist'); if(!box) return;
  const d=await regCall('search?kind=app&q='+encodeURIComponent(STREG.q));
  if(!box.isConnected) return;
  if(d.error){ box.innerHTML=`<p class="mut">The registry can't be reached right now (${esc(d.error)}).</p>`; return }
  studioRegCards(box, (d.items||[]).slice(0,6), $('#st-regget'),
    STREG.q?'Nothing in the registry matches that.':'Nothing in the registry yet.');
}

function studioRegCards(box, items, out, empty){
  if(!items.length){ box.innerHTML=`<p class="mut">${esc(empty)}</p>`; return }
  box.innerHTML=items.map((it,i)=>`<div class="streg-card">
      <span class="streg-ico" aria-hidden="true">${regIconUrl(it.icon_url)?`<img src="${esc(it.icon_url)}" alt="" loading="lazy">`:esc(it.icon||'▦')}</span>
      <span class="streg-nm"><b>${esc(it.name)}</b>${it.summary?`<span>${esc(it.summary)}</span>`:''}
        <span class="streg-meta">${esc(it.publisher||'')}${it.publisher===REG_OFFICIAL?' ✓':''} · v${esc(it.latest||'-')} · ↓ ${Number(it.downloads||0).toLocaleString()} · free</span></span>
      <button class="pact" data-i="${i}">Get</button></div>`).join('');
  box.querySelectorAll('[data-i]').forEach(b=>b.onclick=()=>studioRegGet(items[+b.dataset.i], out));
}

function studioRegGet(it, out){
  regGet(it,'','',{out, done:app=>{ if(app&&app.id){ STUDIO.newName=''; studioSelect(app.id) } }});
}

/* Before a NEW build: what the registry has for these words. True when something was offered
   (the build waits for the person), false to build now. The words stay in the box. */
async function studioRegFirst(prompt){
  const b=$('#st-build'); if(b){ b.disabled=true; b.textContent='Checking…' }
  let d=null;
  try{ d=await Promise.race([regCall('similar?kind=app&q='+encodeURIComponent(prompt)),
                             new Promise(r=>setTimeout(()=>r(null),6000))]) }catch(e){ d=null }
  if(b){ b.disabled=false; b.textContent='Build' }
  const items=(d&&!d.error&&d.items)||[];
  if(!items.length) return false;
  const card=studioLog(`<div class="streg-first">
      <b>Already in the Bento Registry, free</b>
      <span class="mut">${items.length===1?'An app':items.length+' apps'} people shared look like what you asked for. Get one, or build your own.</span>
      <div class="streg-list"></div><div class="streg-get"></div>
      <div class="streg-row"><button class="endbtn" data-own>Build my own</button></div></div>`);
  if(!card) return false;
  studioRegCards(card.querySelector('.streg-list'), items, card.querySelector('.streg-get'), '');
  card.querySelector('[data-own]').onclick=e=>{ e.target.disabled=true; STUDIO._anyway=true; studioBuild() };
  // the list was filled after studioLog scrolled: bring the whole card, Build my own included, into view
  if(STUDIO.log) STUDIO.log.scrollTop=STUDIO.log.scrollHeight;
  // pressing Build again on the same words is the answer too
  STUDIO._offered=prompt; if(b) b.textContent='Build my own';
  return true;
}
