/* Industry packs: a ready company for one kind of business (agentos/industries.py).

   One painter for three places: Settings → Companies, the Office's Company panel and the
   setup's company step. Each host gives a box and a key; the state lives in INDUSTRY.at[key],
   never only in the DOM, because adding a company broadcasts office/agents/company and every
   host repaints while the request is in flight (the Store's REG.coDone lesson). So the box is
   looked up again by its key after every await.

   What the card promises is the pack's missions (`uses`), and the sheet is the server's
   preview of exactly what Add makes, under the name typed. Everything lands switched off. */
var INDUSTRY = (typeof INDUSTRY !== 'undefined' && INDUSTRY) || {packs: null, err: '', loading: null, at: {}};

function industrySt(host){
  return INDUSTRY.at[host] || (INDUSTRY.at[host] = {pick: '', name: '', pv: null, pvFor: '', busy: false, done: null, err: ''});
}
function industryBox(host){ return document.querySelector(`[data-ind-host="${host}"]`) }

async function industryLoad(){
  if(INDUSTRY.packs) return INDUSTRY.packs;
  if(!INDUSTRY.loading) INDUSTRY.loading = apiJSON('/api/companies/industries')
    .then(j=>{ INDUSTRY.packs = j.packs || []; INDUSTRY.err = '' })
    .catch(e=>{ INDUSTRY.err = e.message || String(e) })
    .finally(()=>{ INDUSTRY.loading = null });
  await INDUSTRY.loading;
  return INDUSTRY.packs;
}

/* Put the gallery (or the open pack, or what was just added) into `el`. `after(made)` is
   the host's own follow-up once a company was added. */
function industryMount(el, host, after){
  if(!el) return;
  el.dataset.indHost = host;
  el.classList.add('ind');
  if(after) industrySt(host).after = after;
  if(!INDUSTRY.packs && !INDUSTRY.err){
    el.innerHTML = '<p class="mut">Loading the industries…</p>';
    industryLoad().then(()=>industryMount(industryBox(host), host));
    return;
  }
  industryDraw(el, host);
}

function industryDraw(el, host){
  const S = industrySt(host);
  if(INDUSTRY.err){
    el.innerHTML = `<p class="co-bad">Couldn't load the industries: ${esc(INDUSTRY.err)}</p>`;
    return;
  }
  if(S.done){ industryDoneDraw(el, host, S); return }
  if(!S.pick){ industryGalleryDraw(el, host); return }
  industrySheetDraw(el, host, S);
}

function industryGalleryDraw(el, host){
  el.innerHTML = `<div class="ind-grid">${(INDUSTRY.packs||[]).map(p=>`
    <button class="ind-card" data-ind="${esc(p.id)}" aria-label="${esc(p.label)}: ${esc(p.line)}">
      <span class="ind-ic" style="--tint:${esc(p.tint||'#64748b')}" aria-hidden="true">${uiIcon('ind_'+p.id,24)}</span>
      <b>${esc(p.label)}</b>
      <span class="ind-line">${esc(p.line)}</span>
      <span class="ind-deps">${(p.departments||[]).map(d=>`<span style="--dep:${esc(d.hex||'#64748b')}">${esc(d.name)}</span>`).join('')}</span>
      <span class="ind-count">${esc(String(p.people))} people · ${esc(String(p.missions))} missions</span>
    </button>`).join('')}</div>`;
  el.querySelectorAll('[data-ind]').forEach(b=>b.onclick=()=>{
    const S = industrySt(host), p = (INDUSTRY.packs||[]).find(x=>x.id===b.dataset.ind);
    S.pick = b.dataset.ind; S.name = p ? p.name : ''; S.pv = null; S.pvFor = ''; S.err = '';
    industryDraw(el, host);
    const top = el.querySelector('.ind-sheet'); if(top && top.scrollIntoView) top.scrollIntoView({block: 'nearest'});
  });
}

async function industryPreview(host){
  const S = industrySt(host), key = S.pick + '|' + S.name;
  if(S.pvFor === key || S.busy) return;
  S.pvFor = key; S.err = '';
  try{
    const j = await apiJSON(`/api/companies/industries/${encodeURIComponent(S.pick)}/preview`,
      {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({name: S.name})});
    if(S.pvFor === key) S.pv = j.preview;
  }catch(e){ S.err = e.message || String(e); S.pvFor = '' }
  const el = industryBox(host); if(el && !S.done) industryDraw(el, host);
}

function industrySheetDraw(el, host, S){
  const p = (INDUSTRY.packs||[]).find(x=>x.id===S.pick) || {};
  const pv = S.pv, fresh = pv && S.pvFor === S.pick + '|' + S.name;
  const deps = fresh ? (pv.departments||[]).map(d=>`<div class="ind-dep" style="--dep:${esc(d.hex||'#64748b')}">
      <b>${esc(d.name)}</b>
      <ul>${(d.people||[]).map(x=>`<li>${typeof avatarRecipeImg==='function'?avatarRecipeImg(x.face||x.look,'ind-face',x.name):''}
        <span><b>${x.lead?'★ ':''}${esc(x.title)}</b><span class="mut">${esc(x.name)}</span></span></li>`).join('')}</ul></div>`).join('') : '';
  const notes = fresh ? [...(pv.notes||[]), ...(pv.dropped||[]).map(x=>'Left out: '+x)] : [];
  el.innerHTML = `<div class="ind-sheet">
      <button class="ind-back">← All industries</button>
      <div class="ind-h"><span class="ind-ic" style="--tint:${esc(p.tint||'#64748b')}" aria-hidden="true">${uiIcon('ind_'+(p.id||''),30)}</span>
        <div><b>${esc(p.label||'')}</b><span>${esc(p.line||'')}</span></div></div>
      <label class="ind-name"><span>Its name</span>
        <input maxlength="48" value="${esc(S.name)}" aria-label="The company's name" spellcheck="false" autocomplete="off"></label>
      <div class="ind-sec">What it does for you</div>
      <ul class="ind-uses">${(p.uses||[]).map(u=>`<li><b>${esc(u.title)}</b>
        <span class="mut">${esc(u.department)}, ${esc(u.when)}</span><span>${esc(u.what)}</span></li>`).join('')}</ul>
      <div class="ind-sec">Who's in it</div>
      ${fresh ? `<div class="ind-deps-full">${deps}</div>` : `<p class="mut">${S.err ? esc(S.err) : 'Getting it ready…'}</p>`}
      ${fresh && pv.look && typeof regCompanyLookHTML==='function' ? `<div class="ind-sec">Its office</div>${regCompanyLookHTML(pv.look)}` : ''}
      <div class="ind-sec">Then ask it</div>
      <ul class="ind-asks">${(p.asks||[]).map(a=>`<li>${esc(a)}</li>`).join('')}</ul>
      ${notes.length ? `<ul class="ind-notes">${notes.map(n=>`<li>${esc(n)}</li>`).join('')}</ul>` : ''}
      ${fresh ? `<p class="ind-lands mut">${esc(pv.lands||'')}</p>` : ''}
      <div class="ind-go">${fresh && pv.fits ? `<button class="endbtn primary ind-add">Add ${esc(pv.company.name)}</button>` : ''}
        <span class="mut ind-said" aria-live="polite"></span></div>
    </div>`;
  const q = s=>el.querySelector(s);
  q('.ind-back').onclick = ()=>{ S.pick = ''; S.pv = null; S.pvFor = ''; industryDraw(el, host) };
  const nm = q('.ind-name input');
  nm.onchange = ()=>{ S.name = nm.value.trim() || p.name || ''; S.pv = null; industryDraw(el, host); industryPreview(host) };
  const add = q('.ind-add');
  if(add) add.onclick = ()=>industryAdd(host);
  if(!fresh && !S.err) industryPreview(host);
}

async function industryAdd(host){
  const S = industrySt(host);
  if(S.busy) return;
  S.busy = true;
  const el0 = industryBox(host), b = el0 && el0.querySelector('.ind-add'), said = el0 && el0.querySelector('.ind-said');
  if(b){ b.disabled = true; b.textContent = 'Adding…' }
  if(said) said.textContent = '';
  try{
    const j = await apiJSON(`/api/companies/industries/${encodeURIComponent(S.pick)}`,
      {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({name: S.name})});
    S.done = {company: j.company, asks: j.asks||[], at: Date.now()};
    S.pick = ''; S.pv = null; S.pvFor = '';
    toast(`✓ ${j.company.name} is open`);
    if(typeof officeLoad === 'function') try{ officeLoad() }catch(e){}
    if(S.after) try{ S.after(j) }catch(e){}
  }catch(e){
    toast('could not add it: ' + (e.message || e), {kind: 'err'});
  }finally{ S.busy = false }
  // the host may have repainted while this was out: find its box again
  const el = industryBox(host); if(el) industryDraw(el, host);
}

function industryDoneDraw(el, host, S){
  const c = S.done.company || {};
  el.innerHTML = `<div class="ind-done">
      <b>✓ ${esc(c.name||'')} is open</b>
      <span>${esc(String(c.people||0))} people in ${esc(String(c.departments||0))} departments, and ${esc(String(c.missions||0))} missions. Everything is switched off until you switch it on.</span>
      ${(S.done.asks||[]).length ? `<span class="ind-sec">Try asking</span>
        <div class="ind-try">${S.done.asks.map((a,i)=>`<button class="ind-ask" data-ind-ask="${i}" title="Put it in Chat to send">${esc(a)}</button>`).join('')}</div>` : ''}
      <div class="ind-go"><button class="endbtn primary ind-office">Open its Office</button>
        <button class="endbtn ind-missions">See its missions</button>
        <button class="ind-back ind-another">Add another</button></div></div>`;
  const q = s=>el.querySelector(s);
  q('.ind-office').onclick = ()=>openApp('office');
  q('.ind-missions').onclick = ()=>openApp('jobs');
  q('.ind-another').onclick = ()=>{ S.done = null; industryDraw(el, host) };
  el.querySelectorAll('[data-ind-ask]').forEach(b=>b.onclick=()=>industryTry(S.done.asks[+b.dataset.indAsk]));
}

/* Put a question in Chat for the person to send: never sent for them. */
function industryTry(text){
  openApp('chat');
  setTimeout(()=>{ const i = document.getElementById('input'); if(i){ i.value = text; i.focus(); i.dispatchEvent(new Event('input')) } }, 250);
}
