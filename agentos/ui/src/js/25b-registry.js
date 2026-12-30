/* The Bento Registry tab in the Store (registryhub.py, /api/store/registry/*).

   Browsing needs no account. Publishing walks through sign in (a code by email),
   a publisher name and registering this machine, then a report on the exact bytes
   that would go: a credential stops it, personal details are shown and ticked. An
   app from the registry goes on to the Import door's consent screen and an agent
   to the fork preview, so nothing installs here that couldn't install from a file.

   GUI only by drawing; `bento registry` is the terminal face and the SUI face is
   this same page. State lives in REG (var: the bundle loads this file after 25). */
var REG = REG || {kind:'', q:'', st:null, items:[], pub:null, rep:null, got:null, step:'', email:'', err:'', open:false,
                  src:'', sources:[], warning:'', adding:false};
var REG_KINDS = [['','All'],['app','Apps'],['agent','Agents'],['skill','Skills'],['soul','Souls'],['tool','Tools'],['dataset','Datasets'],['company','Companies'],['scene','Scenes'],['town','Towns'],['reel','Reel styles']];
var REG_ICON = {app:'▦', agent:'◈', skill:'✎', soul:'☼', tool:'⚙', dataset:'▤', company:'⌂', scene:'◐', town:'⌂', reel:'▶'};

var REG_KIND_ONE = {app:'App', agent:'Agent', skill:'Skill', soul:'Soul', tool:'Tool', dataset:'Dataset', company:'Company', scene:'Scene', town:'Town', reel:'Reel style'};

async function renderStoreRegistry(box){
  box.innerHTML = `<div class="reg">
    <div class="reg-bar">
      <label class="reg-search"><svg aria-hidden="true" viewBox="0 0 24 24" width="17" height="17" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>
        <input id="reg-q" type="search" placeholder="Search the Bento Registry" value="${esc(REG.q)}" aria-label="Search the Bento Registry"></label>
      <div class="reg-kinds" role="tablist">${REG_KINDS.map(([k,l])=>
        `<button role="tab" class="${REG.kind===k?'on':''}" aria-selected="${REG.kind===k}" data-k="${k}">${l}</button>`).join('')}</div>
    </div>
    <div id="reg-srcs" class="reg-srcs"></div>
    <div id="reg-upd" class="reg-upd"></div>
    <div id="reg-list" class="reg-grid"><p class="mut">Loading the registry…</p></div>
    <div id="reg-get" data-hold></div>
    <div id="ags-fork"></div>
    <div id="reg-acct" class="reg-acct"><p class="mut">Checking your registry sign-in…</p></div>
    <div class="reg-pub" id="reg-pub">
      <button class="reg-pub-open" id="reg-pub-open"><span class="reg-pub-ico" aria-hidden="true">⇪</span>
        <span class="reg-pub-t"><b>Publish to the registry</b><span>Share an app, an agent, a company, a scene, a town, a reel style, a skill, a soul or a tool. It's checked for secrets first.</span></span>
        <span class="reg-chev" aria-hidden="true">›</span></button>
    </div>
  </div>`;
  box.querySelectorAll('.reg-kinds button').forEach(b=>b.onclick=()=>{REG.kind=b.dataset.k;
    box.querySelectorAll('.reg-kinds button').forEach(x=>{x.classList.toggle('on',x===b);x.setAttribute('aria-selected',x===b)});regSearch()});
  const q = box.querySelector('#reg-q');
  let t = 0;
  q.oninput = ()=>{clearTimeout(t);t=setTimeout(()=>{REG.q=q.value.trim();regSearch()},300)};
  box.querySelector('#reg-pub-open').onclick = ()=>regPublishFrom('','');
  regAcct();
  regSrcLoad(); regSearch(); regUpdPaint();
  regCoDonePaint();
}

async function regCall(path, body){
  const opt = body===undefined ? {} : {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};
  let r, d;
  try{ r = await fetch('/api/store/registry/'+path, opt); d = await r.json() }
  catch(e){ return {ok:false, error:'the server could not be reached'} }
  if(!r.ok && d && !d.error) d.error = 'HTTP '+r.status;
  return d || {ok:false, error:'no answer'};
}

/* A listing's icon is drawn only from the registry's own storage. */
function regIconUrl(u){ return typeof u==='string' && u.startsWith('https://oaculfexvasryxvopbgw.supabase.co/storage/v1/object/public/media/') }

/* Bento's own apps come with their picture (ui/assets/apps); everything else stands as its icon on a quiet ground. */
var REG_SHOWN=['daily-planner','focus-sessions','habit-tracker','kanban-board','meeting-notes'];
function regCover(it){
  const pic=it.kind==='app'&&it.publisher===REG_OFFICIAL&&REG_SHOWN.includes(it.slug);
  return `<div class="reg-cover k-${esc(String(it.kind).replace(/\W/g,''))}" aria-hidden="true">${pic?`<img src="/assets/apps/${esc(it.slug)}.webp" alt="" loading="lazy">`
    :`<span>${regIconUrl(it.icon_url)?`<img src="${esc(it.icon_url)}" alt="" loading="lazy">`:esc(it.icon||REG_ICON[it.kind]||'·')}</span>`}</div>`;
}

/* ---- the account: sign in, a name, this machine ---- */
async function regAcct(){
  const el = document.getElementById('reg-acct'); if(!el) return;
  const st = REG.st = await regCall('status');
  if(st.error){ el.innerHTML = `<p class="mut">${esc(st.error)}</p>`; return }
  if(!st.signed_in){
    const waiting = REG.step==='code';
    const to = st.pending||REG.email;
    el.innerHTML = `<div class="reg-acct-in">
      <div class="reg-acct-t">${waiting
        ? `<b>Check your email</b><span>Type the code we sent to ${esc(to)}.</span>`
        : `<b>Browse freely</b><span>Sign in with your email to publish your own.</span>`}</div>
      <div class="reg-form-in">${waiting
        ? `<input id="reg-code" name="one-time-code" inputmode="numeric" autocomplete="one-time-code" maxlength="10" value="" placeholder="6-digit code" aria-label="Code from the email">
           <button class="pact" id="reg-go">Sign in</button>`
        : `<input id="reg-email" type="email" autocomplete="email" placeholder="you@example.com" value="${esc(REG.email)}" aria-label="Your email">
           <button class="pact" id="reg-go">Send a code</button>`}</div>
      ${waiting?`<div class="reg-links"><button class="reg-link" id="reg-again">Send again</button><button class="reg-link" id="reg-back">Use another email</button></div>`:''}
    </div>
    ${REG.err?`<p class="reg-err" role="alert">${esc(REG.err)}</p>`:''}`;
    el.querySelector('#reg-go').onclick = waiting ? regVerify : regLogin;
    const inp = el.querySelector(waiting?'#reg-code':'#reg-email');
    inp.onkeydown = e=>{if(e.key==='Enter')(waiting?regVerify:regLogin)()};
    if(waiting){
      /* A browser may autofill the email into the code box: it is not a code, so it goes. */
      const tidy = ()=>{ if(/[^0-9\s]/.test(inp.value)) inp.value='' };
      inp.addEventListener('input', ()=>{ if(inp.value.includes('@')) tidy() });
      setTimeout(tidy, 300); inp.onfocus = tidy;
      el.querySelector('#reg-again').onclick = ()=>regLogin(to);
      el.querySelector('#reg-back').onclick = ()=>{REG.step='';REG.err='';regAcct()};
    }
    return;
  }
  if(!st.handle){
    el.innerHTML = `<div class="reg-line">Signed in as ${esc(st.email)}. <b>Choose the publisher name</b> <span class="mut">shown on everything you publish. Your email never is.</span></div>
      <div class="row"><input id="reg-handle" placeholder="lower-case-name" maxlength="32"><button class="pact" id="reg-go">Save</button>
      <button class="endbtn" id="reg-out">Sign out</button></div>`;
    el.querySelector('#reg-go').onclick = async()=>{
      const d = await regCall('handle',{handle:el.querySelector('#reg-handle').value});
      if(d.error) return toast(d.error,{kind:'err'}); regAcct()};
    el.querySelector('#reg-out').onclick = regLogout;
    return;
  }
  if(!st.registered){
    el.innerHTML = `<div class="reg-line">Publishing as <b>${esc(st.handle)}</b>. <span class="mut">Register this machine so it can sign what you publish. Its key stays here.</span></div>
      <div class="row"><input id="reg-mname" placeholder="A name for this machine" maxlength="60">
      <button class="pact" id="reg-go">Register this machine</button><button class="endbtn" id="reg-out">Sign out</button></div>`;
    el.querySelector('#reg-go').onclick = async()=>{
      const d = await regCall('register',{name:el.querySelector('#reg-mname').value});
      if(d.error) return toast(d.error,{kind:'err'}); toast('this machine can publish for you'); regAcct(); regPubPaint()};
    el.querySelector('#reg-out').onclick = regLogout;
    return;
  }
  el.innerHTML = `<div class="reg-acct-in reg-ready">
      <div class="reg-acct-t"><b><span class="reg-dot" aria-hidden="true"></span>Publishing as ${esc(st.handle)}</b>
        <span>From ${esc(st.machine)}, signed in as ${esc(st.email)} ${pInfo('This machine signs what you publish with key '+st.key_id+'. Its private half never leaves this machine.')}</span></div>
      <div class="reg-acct-acts"><button class="reg-ghost" id="reg-rename">Change name</button>
        <button class="reg-ghost" id="reg-out">Sign out</button>
        <button class="reg-ghost" id="reg-rev">Stop this machine publishing</button></div>
    </div>
    ${REG.renaming?`<div class="reg-rename">
        <div class="reg-form-in"><input id="reg-handle" placeholder="lower-case-name" maxlength="32" value="${esc(st.handle)}" aria-label="Publisher name">
          <button class="pact" id="reg-hgo">Save name</button><button class="reg-ghost" id="reg-hno">Cancel</button></div>
        <p>It changes on everything you've published. The name bento is kept for the registry's admins.</p></div>`:''}
    ${REG.err?`<p class="reg-err" role="alert">${esc(REG.err)}</p>`:''}`;
  el.querySelector('#reg-out').onclick = regLogout;
  el.querySelector('#reg-rename').onclick = ()=>{REG.renaming=!REG.renaming;REG.err='';regAcct()};
  if(REG.renaming){
    const save = async()=>{
      const d = await regCall('handle',{handle:el.querySelector('#reg-handle').value});
      if(d.error){ REG.err = 'Not changed: '+d.error+'.'; return regAcct() }
      REG.renaming=false; REG.err=''; toast('you publish as '+d.handle+' now'); regAcct(); regPubPaint();
    };
    el.querySelector('#reg-hgo').onclick = save;
    el.querySelector('#reg-handle').onkeydown = e=>{if(e.key==='Enter')save()};
    el.querySelector('#reg-hno').onclick = ()=>{REG.renaming=false;REG.err='';regAcct()};
  }
  el.querySelector('#reg-rev').onclick = async()=>{
    if(!await osConfirm('Stop this machine publishing?','What it already published stays signed by it. To publish from here again you would register a new key.',{danger:true,confirmText:'Stop it'}))return;
    const d = await regCall('revoke',{}); if(d.error) return toast(d.error,{kind:'err'}); regAcct()};
}

/* A sign-in refusal stays on the card until the next try: a toast is gone before it is read,
   and in the setup wizard it can sit behind the wizard. */
function regBusy(on, label){
  const b = document.getElementById('reg-go'); if(!b) return;
  b.disabled = on; if(on){ b.dataset.was = b.textContent; b.textContent = label }
  else if(b.dataset.was) b.textContent = b.dataset.was;
}
async function regLogin(again){
  if(typeof again==='string') REG.email = again;
  else REG.email = ((document.getElementById('reg-email')||{}).value||'').trim();
  if(!REG.email.includes('@')){ REG.err = 'Type your email address first.'; return regAcct() }
  REG.err = ''; regBusy(true, 'Sending…');
  const d = await regCall('login',{email:REG.email});
  regBusy(false);
  if(d.error){ REG.err = 'The code was not sent: '+d.error+'.'; return regAcct() }
  REG.step = 'code'; toast('a sign-in code is on its way to '+d.to); regAcct();
}
async function regVerify(){
  const code = ((document.getElementById('reg-code')||{}).value||'').replace(/\s+/g,'');
  if(!/^[0-9]{6,10}$/.test(code)){
    REG.err = code.includes('@') ? 'That is your email. Type the 6-digit code from the email instead.'
                                 : 'The code is the 6 digits in the email.';
    return regAcct();
  }
  REG.err = ''; regBusy(true, 'Signing in…');
  const d = await regCall('verify',{code, email:REG.email});
  regBusy(false);
  if(d.error){ REG.err = 'Not signed in: '+d.error+'.'; return regAcct() }
  REG.step = ''; toast('signed in to the Bento registry'); regAcct(); regPubPaint();
}
async function regLogout(){ await regCall('logout',{}); REG.step=''; REG.err=''; regAcct(); regPubPaint() }

/* ---- registries you add beside the Bento Registry (regsources.py) ----
   A GitHub repository or an https address with a bento-registry.json. Adding one shows the
   warning and needs the tick; the chosen one gets a banner that says it again, with what it
   was read at. Everything got from it goes through the same checks and screens. */
async function regSrcLoad(){
  const d = await regCall('sources');
  if(d.error) return;
  REG.sources = d.sources||[]; REG.warning = d.warning||''; REG.admin = d.admin!==false;
  if(REG.src && !REG.sources.some(s=>s.id===REG.src)) REG.src = '';
  regSrcPaint();
}
function regSrcName(){ const s = REG.sources.find(x=>x.id===REG.src); return s ? s.name : 'the Bento Registry' }
function regSrcPaint(info){
  const el = document.getElementById('reg-srcs'); if(!el) return;
  const chips = [{id:'', name:'Bento Registry'}, ...REG.sources];
  const s = REG.sources.find(x=>x.id===REG.src);
  el.innerHTML = `<div class="reg-src-row" role="tablist" aria-label="Which registry">
      ${chips.map(c=>`<button role="tab" class="reg-src ${REG.src===c.id?'on':''}" aria-selected="${REG.src===c.id}" data-src="${esc(c.id)}">${c.id?'':'<span aria-hidden="true">◈</span> '}${esc(c.name)}</button>`).join('')}
      <button class="reg-src reg-src-add" id="reg-src-add" aria-expanded="${REG.adding}">＋ Add a registry</button></div>
    ${REG.adding?`<div class="reg-src-form">
      <p class="reg-src-warn" role="note"><b>Before you add one.</b> ${esc(REG.warning)}</p>
      <div class="reg-form">
        <label class="wide">GitHub repository or address<input id="reg-src-where" placeholder="owner/repo, owner/repo@branch or https://…/bento-registry.json" autocomplete="off" spellcheck="false"></label>
        <label>Call it<input id="reg-src-name" placeholder="Optional" maxlength="60"></label>
        <label class="wide"><span>Its token, if it's private ${pInfo('A private registry (your company’s, or a private GitHub repository) needs a sign-in. The token is kept in your vault and sent only to that registry, never shown again.')}</span>${secretField('reg-src-tok','Leave empty for a public registry')}</label></div>
      ${REG.admin?`<label class="reg-ack"><input type="checkbox" id="reg-src-own"><span>It’s on our own network (an address inside the company)</span></label>`:''}
      <label class="reg-ack"><input type="checkbox" id="reg-src-ok"><span>I understand Bento doesn’t check this registry, and I trust whoever runs it</span></label>
      <div class="prow"><span class="mut grow">Nothing is installed by adding it. ${pInfo('It must have a bento-registry.json at the top. bento registry index FOLDER makes one for a folder of your own packages.')}</span>
        <button class="reg-ghost" id="reg-src-no">Cancel</button><button class="save" id="reg-src-go" disabled>Add it</button></div>
      <p class="reg-err" id="reg-src-err" role="alert" hidden></p></div>`:''}
    ${s?`<div class="reg-src-note"><span class="reg-src-ic" aria-hidden="true">!</span>
      <div class="reg-src-t"><b>${esc(s.name)}</b> <span class="mut">${esc(s.where)}${info&&info.commit?` · read at ${esc(info.commit.slice(0,12))}`:''}${s.token?' · signed in':''}${s.network==='private'?' · on your own network':''}</span>
        <span>Not checked by Bento. Whoever runs it decides what it lists. Everything is still checked here before it’s installed.</span>
        ${info&&info.dropped?`<span class="mut">${info.dropped} listing${info.dropped>1?'s':''} left out because they couldn’t be read.</span>`:''}</div>
      <button class="reg-ghost" id="reg-src-rm">Remove</button></div>`:''}`;
  el.querySelectorAll('[data-src]').forEach(b=>b.onclick=()=>{ REG.src=b.dataset.src; REG.adding=false; regSrcPaint(); regSearch();
    const q=document.getElementById('reg-q'); if(q) q.placeholder='Search '+regSrcName() });
  el.querySelector('#reg-src-add').onclick = ()=>{ REG.adding=!REG.adding; regSrcPaint(info);
    if(REG.adding) setTimeout(()=>document.getElementById('reg-src-where')?.focus(), 50) };
  if(REG.adding){
    const ok = el.querySelector('#reg-src-ok'), go = el.querySelector('#reg-src-go'), where = el.querySelector('#reg-src-where');
    const can = ()=>{ go.disabled = !(ok.checked && where.value.trim()) };
    ok.onchange = can; where.oninput = can;
    el.querySelector('#reg-src-no').onclick = ()=>{ REG.adding=false; regSrcPaint(info) };
    go.onclick = async()=>{
      go.disabled = true; go.textContent = 'Reading it…';
      const own = el.querySelector('#reg-src-own'), tok = el.querySelector('#reg-src-tok');
      const d = await regCall('sources', {where:where.value.trim(), name:el.querySelector('#reg-src-name').value.trim(), understood:ok.checked,
        token:tok?tok.value.trim():'', private:!!(own&&own.checked)});
      if(tok) tok.value='';
      if(d.error){ const e=el.querySelector('#reg-src-err'); e.hidden=false; e.textContent='Not added: '+d.error+'.'; go.textContent='Add it'; can(); return }
      toast(`added ${d.source.name}: ${d.count} listed`);
      REG.adding=false; REG.src=d.source.id; await regSrcLoad(); regSearch();
    };
  }
  const rm = el.querySelector('#reg-src-rm');
  if(rm) rm.onclick = async()=>{
    if(!await osConfirm('Remove '+s.name+'?','You can add it again later. What you installed from it stays, and stops hearing of updates.',{confirmText:'Remove'})) return;
    const r = await fetch('/api/store/registry/sources/'+encodeURIComponent(s.id),{method:'DELETE'});
    if(!r.ok) return toast('it wasn’t removed',{kind:'err'});
    REG.src=''; regSrcLoad(); regSearch();
  };
}

/* ---- browsing ---- */
// Bento's own publisher name (registryhub.OFFICIAL), the name of its site
var REG_OFFICIAL='bentoboxos';
async function regSearch(){
  const el = document.getElementById('reg-list'); if(!el) return;
  const d = await regCall('search?q='+encodeURIComponent(REG.q)+'&kind='+encodeURIComponent(REG.kind)+(REG.src?'&source='+encodeURIComponent(REG.src):''));
  if(REG.src && !d.error) regSrcPaint(d.source);
  if(d.error){ el.innerHTML = `<p class="mut">${esc(d.error)}</p>`; return }
  REG.items = d.items || [];
  if(!REG.items.length){
    el.innerHTML = `<div class="reg-empty"><span aria-hidden="true">◇</span><b>${REG.q?'Nothing matches that':'Nothing here yet'}</b>
      <span>${REG.q?'Try another word, or look under All.':REG.src?'This registry lists nothing of this kind.':'Be the first: publish something below.'}</span></div>`; return }
  el.innerHTML = REG.items.map((it,i)=>`<article class="reg-card">${regCover(it)}
      <div class="reg-card-top"><span class="reg-ico" aria-hidden="true">${regIconUrl(it.icon_url)?`<img src="${esc(it.icon_url)}" alt="" loading="lazy">`:esc(it.icon||REG_ICON[it.kind]||'·')}</span>
        <span class="reg-kind">${esc(REG_KIND_ONE[it.kind]||it.kind)}</span>
        ${it.publisher===REG_OFFICIAL?`<span class="reg-badge" title="Published by Bento, the makers of bentoboxos.com">✓ ${REG_OFFICIAL}</span>`:''}</div>
      <h3 class="reg-name">${esc(it.name)}</h3>
      <p class="reg-sum">${esc(it.summary||'No description yet.')}</p>
      ${it.verdict&&it.verdict!=='pass'?`<span class="reg-flag">⚠ ${it.verdict==='review'?'Has personal details':esc(it.verdict)}</span>`:''}
      <span class="reg-meta"><span>${esc(it.publisher||'')}</span><span>v${esc(it.latest||'-')}</span>${it.source
        ?`<span class="${it.signed?'':'reg-unsigned'}">${it.signed?'signed':'unsigned'}</span>`
        :`<span title="downloads">↓ ${Number(it.downloads||0).toLocaleString()}</span>`}</span>
      <div class="reg-foot">
        ${Number(it.version_count)>1?`<button class="reg-link" data-ver="${i}">${it.version_count} versions</button>`:'<span></span>'}
        <button class="endbtn" data-get="${i}">Get</button>
      </div>
    </article>`).join('');
  el.querySelectorAll('[data-get]').forEach(b=>b.onclick=()=>regGet(REG.items[+b.dataset.get]));
  el.querySelectorAll('[data-ver]').forEach(b=>b.onclick=()=>regVersions(REG.items[+b.dataset.ver]));
}

async function regVersions(it){
  const out = document.getElementById('reg-get');
  const d = await regCall('versions?kind='+encodeURIComponent(it.kind)+'&slug='+encodeURIComponent(it.slug));
  if(d.error) return toast(d.error,{kind:'err'});
  const vs = d.versions||[];
  // each version against the one before it: what it started or stopped asking for
  const diff = i=>{ const a=((vs[i+1]||{}).report||{}).needs_words, b=((vs[i]||{}).report||{}).needs_words;
    if(!a||!b) return [];
    return b.filter(w=>!a.includes(w)).map(w=>'new: '+w).concat(a.filter(w=>!b.includes(w)).map(w=>'no longer: '+w)) };
  out.innerHTML = `<div class="ghint"><b>${esc(it.name)}</b>: versions
    ${vs.map((v,i)=>{ const ai=(v.report||{}).ai, ch=diff(i);
      return `<div class="reg-vrow"><div class="prow"><b>${esc(v.version)}</b>
      <span class="mut">${esc((v.created_at||'').slice(0,10))} · ↓ ${Number(v.downloads||0)}${v.yanked?' · withdrawn':''}</span>
      ${ai?`<span class="reg-pill v-${esc(ai.verdict)}" title="${esc((ai.model||'')+' · '+(ai.at||'').slice(0,10))}">AI: ${esc(REG_AI_WORDS[ai.verdict]||ai.verdict)}</span>`:''}
      <span class="grow">${esc(v.notes||'')}</span>
      ${v.yanked?'':`<button class="endbtn" data-v="${esc(v.version)}">Get this one</button>`}</div>
      ${ch.length?`<ul class="reg-changes">${ch.map(c=>`<li class="${c.startsWith('new:')?'up':'down'}">${esc(c)}</li>`).join('')}</ul>`:''}</div>`}).join('')}</div>`;
  out.querySelectorAll('[data-v]').forEach(b=>b.onclick=()=>regGet(it, b.dataset.v));
  out.scrollIntoView({block:'nearest'});
}

function regReportHTML(rep, title){
  const row = (cls, mark, x)=>`<div class="reg-f ${cls}"><b aria-hidden="true">${mark}</b> <span>${esc(x.what)}${x.line?`, line ${x.line}`:''}${x.excerpt?` <code>${esc(x.excerpt)}</code>`:''}</span></div>`;
  const words = {blocked:'Can’t be published as it is', review:'Look at these first', caution:'The app scan has notes', pass:'Nothing personal or secret found'};
  const sec = (rep.security&&rep.security.findings)||[];
  return `<div class="reg-rep v-${esc(rep.verdict)}">
    <div class="reg-rep-h"><b>${esc(title||words[rep.verdict]||rep.verdict)}</b>
      <span class="mut">${Number(rep.bytes||0).toLocaleString()} bytes checked on this machine</span></div>
    ${(rep.blocking||[]).map(b=>row('bad','✗',b)).join('')}
    ${(rep.warnings||[]).map(w=>row('warn','!',w)).join('')}
    ${sec.map(f=>`<div class="reg-f note"><b aria-hidden="true">·</b> <span>line ${esc(f.line)}: ${esc(f.note)}</span></div>`).join('')}
    ${(rep.permissions||[]).length&&!(rep.needs_words||[]).length?`<div class="reg-f note"><b aria-hidden="true">·</b> <span>asks for ${esc(rep.permissions.slice(0,10).join(', '))}${rep.permissions.length>10?' …':''}</span></div>`:''}
  </div>${regAiHTML(rep.security&&rep.security.ai, rep.kind)}${regNeedsHTML(rep.needs_words, rep.changes, rep.latest)}${regReqHTML(rep.requirements)}${regClaimsShownHTML(rep)}${regCompanyShownHTML(rep)}${regSceneShownHTML(rep)}${regDocsShownHTML(rep)}`;
}
function regClaimsShownHTML(rep){
  if(rep.kind!=='dataset' || !(rep.claims_words||[]).length) return '';
  return `<div class="reg-needs"><b>What its page will say you claim</b>
    <ul>${rep.claims_words.map(w=>`<li>${esc(w)}</li>`).join('')}</ul></div>`;
}

/* The Python packages as pip reads them, pinned when published: what an installing machine needs. */
function regReqHTML(req){
  if(!req) return '';
  return `<div class="reg-needs"><b>requirements.txt</b>
    <pre class="reg-pre reg-req">${esc(req)}</pre>
    <p class="sub mut">${/# no version/.test(req)?'Some couldn’t be pinned, because no version could be found for them.':'Pinned to the versions it was published with.'} Nothing is installed for you: install them where its code runs.</p></div>`;
}
function regDocsShownHTML(rep){
  if(rep.kind!=='app') return '';
  return `<div class="reg-f note"><b aria-hidden="true">·</b> <span>${rep.readme?'README included':'No README'} · disclaimer included${rep.media&&rep.media.length?` · ${rep.media.length} picture${rep.media.length>1?'s':''}`:''}</span></div>`;
}

/* The AI's review, as it is kept in the signed manifest: who read it, with what, and when. */
var REG_AI_WORDS = {clean:'No concerns', concerns:'Has concerns', unchecked:'Not reviewed'};
function regAiHTML(ai, kind){
  if(!ai) return kind==='app' ? `<div class="reg-ai v-unchecked"><div class="reg-ai-h"><span class="reg-ai-mark" aria-hidden="true">✦</span>
      <b>AI security review</b><span class="reg-pill">Not reviewed</span></div></div>` : '';
  const when = ai.at ? new Date(ai.at).toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'}) : '';
  return `<div class="reg-ai v-${esc(ai.verdict||'unchecked')}">
    <div class="reg-ai-h"><span class="reg-ai-mark" aria-hidden="true">✦</span><b>AI security review</b>
      <span class="reg-pill">${esc(REG_AI_WORDS[ai.verdict]||ai.verdict||'')}</span></div>
    <div class="reg-ai-by">${ai.model?`by <b>${esc(ai.model)}</b>`:'no model answered'}${when?` · ${esc(when)}`:''}${ai.why?` · ${esc(ai.why)}`:''}</div>
    ${(ai.findings||[]).map(f=>`<div class="reg-f ${f.severity==='high'?'bad':'warn'}"><b aria-hidden="true">${f.severity==='high'?'✗':'!'}</b>
      <span>${f.line?`line ${esc(f.line)}: `:''}${esc(f.note)}</span></div>`).join('')}
    <p class="sub mut">It goes inside the package, so the registry and anyone installing it see the same review.</p>
  </div>`;
}

/* What the app will ask for once installed, and what changed since the last version. */
function regNeedsHTML(words, changes, latest){
  if(!(words||[]).length) return '';
  return `<div class="reg-needs"><b>When it’s installed, it</b>
    <ul>${words.map(w=>`<li>${esc(w)}</li>`).join('')}</ul>
    ${(changes||[]).length?`<div class="reg-changes"><b>Since ${esc(latest||'the last version')}</b>
      <ul>${changes.map(c=>`<li class="${c.startsWith('new:')?'up':'down'}">${esc(c)}</li>`).join('')}</ul></div>`:''}
  </div>`;
}

/* The licence a package carries, in its one sentence (licences.py), and what it means behind a
   tap: what anyone may do, what they must do in return, what it doesn't give, and when to pick it.
   None given says what that means. Asked for as "we need a greater understanding of the licenses". */
function regLicenceHTML(l, label){
  if(!l) return '';
  if(!l.id) return `<div class="reg-lic none"><b>${esc(label)}</b><span>${esc(l.words)}</span></div>`;
  return `<div class="reg-lic"><b>${esc(label)} ${l.url?`<a href="${esc(l.url)}" target="_blank" rel="noopener">${esc(l.name)}</a>`:esc(l.name)}</b>
    <span class="reg-lic-kind">${esc(l.kind_words||'')}</span><span>${esc(l.words)}</span>
    ${(l.can||[]).length?`<details class="reg-lic-more"><summary>What this means</summary>${regLicenceListsHTML(l)}</details>`:''}</div>`;
}
function regLicenceListsHTML(l){
  const col = (head, rows, cls)=> rows&&rows.length ? `<div class="reg-lic-col ${cls}"><b>${esc(head)}</b>
    <ul>${rows.map(w=>`<li>${esc(w)}</li>`).join('')}</ul></div>` : '';
  return `<div class="reg-lic-cols">${col('Anyone may', l.can, 'can')}${col('In return they must', l.must, 'must')}${col('It doesn’t let them', l.cannot, 'cannot')}</div>
    ${l.pick?`<p class="sub reg-lic-pick">Choose it when: ${esc(l.pick)}</p>`:''}`;
}
/* What the check found about licences: the live version going out without one, and what the
   licences of the libraries an app loads mean for the one chosen (licences.cautions). */
function regLicenceNotesHTML(rep){
  const rows = [];
  if(rep.live_unlicensed) rows.push(`Version ${rep.latest||''} on the registry has no licence, so nobody may copy or share it yet. Publishing this version gives it one.`);
  for(const n of rep.licence_notes||[]) rows.push(n);
  return rows.length ? `<div class="reg-lic-notes"><b>About licences</b><ul>${rows.map(x=>`<li>${esc(x)}</li>`).join('')}</ul></div>` : '';
}
/* Every licence side by side, on the four questions people ask first. */
function regLicenceTableHTML(list, note){
  const yes = v=> v ? '<span class="reg-yes">Yes</span>' : '<span class="reg-no">No</span>';
  return `<details class="reg-lic-all"><summary>Compare all licences</summary>
    <div class="reg-lic-tw"><table class="reg-lic-table"><thead><tr><th>Licence</th><th>Make money with it</th>
      <th>Must keep the notice or credit</th><th>Changes stay under it</th><th>Patents granted</th></tr></thead><tbody>
    ${(list||[]).map(l=>{ const g=l.at_a_glance||{}; return `<tr><th scope="row">${esc(l.name)}<span class="sub mut">${esc(l.kind_words||'')}</span></th>
      <td data-h="Make money with it">${yes(g.money)}</td><td data-h="Keep the notice or credit">${yes(g.credit)}</td>
      <td data-h="Changes stay under it">${yes(g.alike)}</td><td data-h="Patents granted">${yes(g.patent)}</td></tr>` }).join('')}
    </tbody></table></div>${note?`<p class="sub mut">${esc(note)}</p>`:''}</details>`;
}

/* `opts.out` draws the check somewhere else than the Store's (App Studio's own list),
   and `opts.done(app)` hears an app that went through its consent screen. */
async function regGet(it, version, into, opts){
  opts = opts||{};
  const out = opts.out || document.getElementById('reg-get'); if(!out) return;
  out.innerHTML = '<p class="mut">Downloading and checking it…</p>';
  const d = await regCall('get',{ref:it.kind+'/'+it.slug, version:version||'', source:it.source||''});
  if(d.error){ out.innerHTML = `<div class="ghint" style="border-color:var(--err)">${esc(d.error)}</div>`; return }
  REG.got = d;
  const head = d.source ? `<div class="reg-line">✓ <b>${esc(d.name||it.name)} ${esc(d.version)}</b> from ${esc(d.source_name)}${d.commit?` at ${esc(d.commit.slice(0,12))}`:''}.
      ${d.signed?'The file matches its publisher’s signature.':'The file matches the registry’s record of it.'}</div>
      ${d.signed?'':`<div class="sub reg-unsigned">${esc(d.signed_words)}</div>`}
      <div class="sub ${d.pin_status==='changed-key'||d.pin_status==='changed-source'?'reg-bad':''}">${esc(d.pin_note)}</div>
      <p class="reg-src-warn">${esc(d.warning)}</p>`
    : `<div class="reg-line">✓ <b>${esc(d.name||it.name)} ${esc(d.version)}</b> by ${esc(d.publisher)}. The file matches the publisher’s signature.
      ${d.revoked?'<span class="reg-flag">its machine was revoked since</span>':''}</div>
      <div class="sub ${d.pin_status==='changed-key'?'reg-bad':''}">${esc(d.pin_note)}</div>
      ${regLicenceHTML(d.licence, 'Licence')}
      ${d.bento_terms?`<p class="reg-terms">${esc(d.bento_terms)}</p>`:''}`;
  if(d.kind==='app'){
    out.innerHTML = `<div class="ghint">${head}${regReportHTML(d.local,'Checked again here')}</div>`;
    // what the registry's signature check found goes on the consent screen too: the package's own
    // signature is a different thing (an app export is usually unsigned), and "Unverified" alone misled
    // an update keeps the person's own changes: the server merges them in (appmerge.py), and
    // the registry's file, not the merge, is what the next update is measured against
    const merge = !!(it.update && into && opts.merge !== false);
    await storeImportStage({package:d.package}, async dd=>{ await regCall('pin',{sha256:d.sha256, app_id:(dd&&dd.id)||'',
          app_v:(dd&&dd.merge&&dd.merge.registry_v)||0}); regUpdDone(it);
        if(opts.done) opts.done(dd||{}); else if(dd&&dd.merge&&typeof appVerPulled==='function') appVerPulled(dd.id, dd) },
      {into, merge, version:d.version, registry:{publisher:d.publisher, revoked:!!d.revoked}});
    return;
  }
  if(d.kind==='agent'){
    out.innerHTML = `<div class="ghint">${head}${regReportHTML(d.local,'Checked again here')}
      ${it.update?'<p class="sub">Forking the new version adds what it has that you don’t. What you already have stays as it is.</p>':''}</div>`;
    await agsPreview(d.package, it.slug);
    await regCall('pin',{sha256:d.sha256}); regUpdDone(it);
    return;
  }
  if(d.kind==='company'){ regCompanyGet(d, it, out, head); return }
  if(d.kind==='town'){ regTownGet(d, it, out, head); return }
  if(d.kind==='reel'){ regReelGet(d, it, out, head); return }
  if(d.kind==='scene'){ regSceneGet(d, it, out, head); return }
  const p = d.preview||{};
  const body = d.kind==='tool'
    ? `<pre class="reg-pre">${esc(JSON.stringify(p.mcp,null,1))}</pre>${it.update?'':'<p class="sub mut">It arrives switched off, with any keys for you to fill in.</p>'}`
    : d.kind==='dataset' ? regDatasetPreviewHTML(p)
    : `<pre class="reg-pre">${esc(p.content||'')}</pre>`;
  const verb = it.update
    ? {skill:'Update the skill', soul:'Save the new version beside your soul', tool:'Update the tool'}[d.kind]
    : {skill: p.exists?'':'Install the skill', soul:'Save it beside your soul', tool: p.exists?'':'Add the tool, switched off',
       dataset:'Add it to Train'}[d.kind];
  const upNote = it.update && d.kind==='tool' ? '<p class="sub">It’s switched off again after the update, because what it runs may have changed. The keys you filled in are kept.</p>'
    : it.update && d.kind==='skill' ? '<p class="sub">This replaces the text of the skill you installed from this listing.</p>' : '';
  out.innerHTML = `<div class="ghint">${head}${regReportHTML(d.local,'Checked again here')}
    ${d.kind==='soul'?'<p class="sub">Your agent keeps its own soul. This is saved as a file for you to read, and you choose whether to use any of it.</p>':''}
    ${body}${upNote}
    <div class="prow">${verb?`<button class="save" id="reg-inst">${verb}</button>`:`<span class="mut">You already have one called ${esc(p.name||it.slug)}. It was left as it is.</span>`}</div></div>`;
  const b = out.querySelector('#reg-inst');
  if(b) b.onclick = async()=>{
    const acc = out.querySelector('#reg-acc');
    if(acc && !acc.checked) return toast('Tick that you will use it under its licence first',{kind:'warn'});
    const r = await regCall('install',{sha256:d.sha256, update:!!it.update, accept_licence: !!(acc&&acc.checked)});
    if(r.error) return toast(r.error,{kind:'err'});
    toast((r.updated?'updated ':'installed ')+r.installed); out.innerHTML=''; refreshApp('store');
    regUpdDone(it);
  };
}

/* ---- publishing ----
   Publishing has a window of its own (APPS.publish). It sat inside the Store's Registry tab, and
   every `apps` broadcast (a publish sends one itself) rebuilt the Store: the card went back to its
   first choices, the report and the "Published" line vanished, and a request from App Studio that
   had not finished checking picked the old app again on every repaint. Reported as "it doesn't
   refresh, or it goes back to selecting the old values when I change anything".
   So: the window is drawn when it opens and when you sign in, never by a broadcast; what you chose
   lives in REG.form and every paint starts from it; a request from elsewhere (REG.want) is taken
   once, at the paint that receives it; the lists are asked for again at every paint, and a new or
   changed app only refreshes the list in place (regPubLists), keeping what is chosen. */
function regPublishFrom(kind, item){
  if(kind) REG.want = {kind, item: String(item)};
  const had = typeof winsOf==='function' && winsOf('publish').length;
  openApp('publish');
  if(had) regPubPaint();          // an open window isn't drawn again by openApp
}
function renderRegPublish(box){
  box.innerHTML = `<div class="reg reg-pubwin"><div id="reg-pub-body"><p class="mut">Loading what you could publish…</p></div></div>`;
  REG.pub = null;                 // asked again each time the window opens: new apps, new versions
  regPubPaint();
}
// The choice in the window, read as it is now.
function regPubSel(){
  const v = id=>(document.getElementById(id)||{}).value||'';
  return {kind: v('rp-kind'), item: v('rp-item'), lic: v('rp-lic')};
}
function regPubKeep(){ const f = regPubSel(); if(f.kind) REG.form = f }
function regItemsHTML(can, k){
  const list = can[k]||[];
  const opts = l=>l.map(x=>`<option value="${esc(x.id)}">${esc(x.name)}</option>`).join('');
  const own = k==='app' ? (can.samples||[]) : [];
  return (list.length||own.length)
    ? (own.length ? `<optgroup label="Bento's own apps">${opts(own)}</optgroup>`
                    + (list.length?`<optgroup label="Your apps">${opts(list)}</optgroup>`:'')
                  : opts(list))
    : '<option value="">nothing of this kind here yet</option>';
}
// A new or renamed app: the list is asked again and redrawn in place, the choice kept.
async function regPubLists(){
  const sel = document.getElementById('rp-item'); if(!sel) return;
  const can = await regCall('publishables'); if(can.error || !sel.isConnected) return;
  REG.pub = can;
  const k = (document.getElementById('rp-kind')||{}).value||'app', cur = sel.value;
  sel.innerHTML = regItemsHTML(can, k);
  if([...sel.options].some(o=>o.value===cur)) sel.value = cur;
}
async function regPubPaint(){
  const el = document.getElementById('reg-pub-body'); if(!el) return;
  const st = REG.st = await regCall('status');
  if(!el.isConnected) return;
  if(!st.can_publish){
    el.innerHTML = `<div class="reg-pubwin-in"><p class="mut">${esc(st.next||'Sign in to the Bento Registry to publish.')}</p>
      <button class="pact" id="rp-signin">Open the Registry to sign in</button></div>`;
    el.querySelector('#rp-signin').onclick = ()=>{ if(typeof STORE_TAB!=='undefined') STORE_TAB='registry'; openApp('store'); refreshApp('store') };
    return;
  }
  const can = REG.pub || (REG.pub = await regCall('publishables'));
  if(!el.isConnected) return;
  // what to show: a request from elsewhere, taken now and only now; else what you had chosen
  const want = REG.want; REG.want = null;
  if(want){ REG.form = {kind: want.kind, item: want.item, lic: ''}; REG.rep = null }
  const kinds = ['app','agent','skill','soul','tool','dataset','company','scene','town','reel'];
  el.innerHTML = `<div class="reg-pubwin-in">
    <div class="reg-pubwin-head"><span class="reg-pub-ico" aria-hidden="true">⇪</span>
      <div><b>Publish to the Bento Registry</b><span class="sub mut">You publish as ${esc(st.handle||'you')}. Nothing is sent until you press Publish.</span></div></div>
    <div class="reg-form">
      <label>What<select id="rp-kind">${kinds.map(k=>`<option value="${k}">${REG_KIND_ONE[k]}</option>`).join('')}</select></label>
      <label>Which<select id="rp-item"></select></label>
      <label id="rp-lic-l">Licence<select id="rp-lic"><option value="">Choose one…</option>${(can.licences||[]).map(l=>`<option value="${esc(l.id)}">${esc(l.name)}</option>`).join('')}</select></label>
      <button class="pact" id="rp-check">Check it</button>
    </div>
    <p class="sub reg-lic-says" id="rp-lic-says"></p>
    <div id="rp-lic-more"></div>
    <div id="rp-lic-all">${regLicenceTableHTML(can.licences, can.licence_note)}</div>
    <div id="rp-people"></div>
    <p class="sub reg-hint" id="rp-hint"></p>
    <div id="rp-pics"></div>
    <div id="rp-docs"></div>
    <div id="rp-rep"></div></div>`;
  const kindEl = el.querySelector('#rp-kind'), itemEl = el.querySelector('#rp-item'), licEl = el.querySelector('#rp-lic');
  const foot = ()=>{ const r=el.querySelector('#rp-rep'); if(r) r.innerHTML = regFootHTML(); regFootWire() };
  // a report still standing for exactly this choice is drawn again, not thrown away
  const showRep = ()=>{
    const f = regPubSel(), rep = REG.rep;
    if(rep && REG.repFor && REG.repFor.kind===f.kind && REG.repFor.item===f.item && (REG.repFor.lic===f.lic || f.kind==='dataset')) regRepShow(rep, f.kind, f.item);
    else { REG.rep = null; foot() }
  };
  const fillItems = ()=>{ itemEl.innerHTML = regItemsHTML(can, kindEl.value) };
  // The licence it went out under last time, so the next version starts there.
  // Something never shared under one starts on the permissive suggestion (licences.DEFAULT), said so.
  let licSuggested = false;
  const licFor = ()=>{
    const k = kindEl.value, v = itemEl.value;
    const row = [...(can[k]||[]), ...(k==='app'?(can.samples||[]):[])].find(x=>x.id===v);
    licEl.value = (row&&row.licence) || '';
    licSuggested = !!(row&&row.licence_suggested);
  };
  const licSays = ()=>{
    const id = licEl.value, l = (can.licences||[]).find(x=>x.id===id);
    const says = el.querySelector('#rp-lic-says');
    // a dataset's licence is a data licence, chosen with its claims below
    const data = kindEl.value==='dataset';
    el.querySelector('#rp-lic-l').hidden = data;
    says.textContent = data ? '' : l ? l.words + (licSuggested && can.licence_default && id===can.licence_default.id
      ? ' ' + can.licence_default.words : '') : 'Choose the licence people may use it under. It goes inside the signed package.';
    el.querySelector('#rp-lic-more').innerHTML = !data && l ? `<details class="reg-lic-more"><summary>What ${esc(l.name)} means</summary>${regLicenceListsHTML(l)}</details>` : '';
    el.querySelector('#rp-lic-all').hidden = data;
    el.querySelector('#rp-check').disabled = !l && !data;
    const b2 = document.getElementById('rp-check2'); if(b2) b2.disabled = !l && !data;
  };
  // The badge line is about Bento's own apps, so it shows only while one of them is chosen.
  const hintFor = ()=>{
    const hint = el.querySelector('#rp-hint'), v = itemEl.value;
    if(hint) hint.textContent = v.startsWith('sample:') && st.handle!=='bento'
      ? `Bento's own apps get the Bento badge when published as bento. You publish as ${st.handle}.` : '';
  };
  const extras = ()=>{ hintFor(); regPicsPaint(); regDocsPaint(); regPeoplePaint(can) };
  // what you change is kept at once; a change after a check means checking again
  const changed = (note)=>{
    regPubKeep(); licSays(); extras();
    if(REG.rep){ REG.rep = null; const r=el.querySelector('#rp-rep'); if(r){ r.innerHTML = regFootHTML(note); regFootWire() } }
    else foot();
  };
  kindEl.onchange = ()=>{ fillItems(); licFor(); changed() };
  itemEl.onchange = ()=>{ licFor(); changed() };
  licEl.onchange = ()=>{ licSuggested = false; changed(REG.rep ? 'The licence changed, so check it again.' : '') };
  el.querySelector('#rp-check').onclick = regCheck;
  // start from the kept choice
  const f = REG.form || {};
  if(f.kind && kinds.includes(f.kind)) kindEl.value = f.kind;
  fillItems();
  const has = v=>[...itemEl.options].some(o=>o.value===v);
  if(f.item && has(f.item)) itemEl.value = f.item;
  else if(want && want.item) toast(`${REG_KIND_ONE[want.kind]||'That'} isn't in the list of what you can publish`,{kind:'warn'});
  licFor();
  if(f.lic && (!want) && [...licEl.options].some(o=>o.value===f.lic)) licEl.value = f.lic;
  licSays(); extras(); regPubKeep();
  if(want && itemEl.value===want.item){
    // a dataset opens on its claims, which are asked first; anything else is checked straight away
    if(want.kind==='dataset'){ foot(); setTimeout(()=>document.querySelector('.reg-claims')?.scrollIntoView({block:'start'}),400) }
    else if(licEl.value) regCheck(); else foot();
  } else showRep();
}

/* The end of the card always says what happens next. Publish appears here once the check has
   run: reported as "there is no option to publish", because the only Check it was at the top
   and the pictures and the README came after it. */
function regFootHTML(note){
  return `<div class="reg-pubfoot">${note?`<p class="mut">${esc(note)}</p>`:''}
    <div class="reg-pubfoot-row"><div class="reg-pubfoot-t"><b>Ready to publish?</b>
      <span class="sub mut">Check it first: your Bento reads it for secrets and personal details${
        ((document.getElementById('rp-kind')||{}).value==='app')?', and your AI reviews its security':''}. Then Publish appears here.</span></div>
      <button class="save" id="rp-check2">Check it and continue</button></div></div>`;
}
function regFootWire(){ const b=document.getElementById('rp-check2'); if(!b) return; b.onclick=regCheck;
  const lic=document.getElementById('rp-lic'), data=(document.getElementById('rp-kind')||{}).value==='dataset';
  if(lic && !lic.value && !data) b.disabled = true }

/* A picture to fall back on when no image service answers: drawn here in the browser, from the
   app's own icon or its initials, so it needs nothing but this page. */
var REG_PALETTES = [['#6ff0d8','#38bdf8'],['#a78bfa','#6366f1'],['#fb923c','#f43f5e'],
                    ['#4ade80','#0ea5e9'],['#facc15','#f97316'],['#f472b6','#8b5cf6']];
function regIconMark(name, emoji){
  if(emoji && !/^[\w\s]+$/.test(emoji)) return emoji;
  const w = String(name||'').trim().split(/\s+/).filter(Boolean);
  return ((w[0]||'A')[0] + (w[1]?w[1][0]:'')).toUpperCase();
}
function regDrawIcon(size, pal, mark){
  const c = document.createElement('canvas'); c.width = c.height = size;
  const g = c.getContext('2d'), r = size*.22;
  const gr = g.createLinearGradient(0,0,size,size); gr.addColorStop(0,pal[0]); gr.addColorStop(1,pal[1]);
  g.fillStyle = gr; g.beginPath(); g.moveTo(r,0); g.arcTo(size,0,size,size,r); g.arcTo(size,size,0,size,r);
  g.arcTo(0,size,0,0,r); g.arcTo(0,0,size,0,r); g.closePath(); g.fill();
  const emoji = !/^[A-Z0-9]{1,2}$/.test(mark);
  g.fillStyle = 'rgba(11,16,32,.88)'; g.textAlign = 'center'; g.textBaseline = 'middle';
  g.font = `${emoji?'':'700 '}${Math.round(size*(emoji?.5:mark.length>1?.38:.48))}px ${emoji?'"Noto Color Emoji","Apple Color Emoji","Segoe UI Emoji",sans-serif':'Geist,Inter,system-ui,sans-serif'}`;
  g.fillText(mark, size/2, size/2 + size*(emoji?.03:.02));
  return c.toDataURL('image/png');
}

/* Asked before it goes: an icon, and pictures of it working. Both optional; both shown on the
   registry and on bentoboxos.com, and named by their hashes inside the signed manifest. */
async function regPicsPaint(){
  const box = document.getElementById('rp-pics'); if(!box) return;
  const kind = (document.getElementById('rp-kind')||{}).value, item = (document.getElementById('rp-item')||{}).value||'';
  if(kind!=='app' || !item || item.startsWith('sample:')){ box.innerHTML=''; return }
  const d = await regCall('media/'+encodeURIComponent(item));
  if(!box.isConnected) return;            // the Store repainted while this was asked: the new card paints itself
  if(d.error){ box.innerHTML=''; return }
  const src = m=>'/api/store/registry/media/'+encodeURIComponent(item)+'/'+encodeURIComponent(m.name)+'?t='+m.sha256.slice(0,8);
  const icon = (d.media||[]).find(m=>m.role==='icon'), shots = (d.media||[]).filter(m=>m.role==='shot');
  const app = (typeof USERAPPS!=='undefined'&&USERAPPS||[]).find(a=>a.id===item)||{};
  const mark = regIconMark(app.name || (document.querySelector('#rp-item option:checked')||{}).textContent, app.icon);
  box.innerHTML = `<div class="reg-pics">
    <div class="reg-pics-h"><b>Add an icon and pictures?</b>
      <span class="mut">They show on the registry and on bentoboxos.com. You can skip this.</span></div>
    <div class="reg-pics-row">
      <div class="reg-pic-icon">${icon?`<img src="${src(icon)}" alt="Icon">`:'<span aria-hidden="true">▦</span>'}</div>
      <div class="reg-pics-act"><b>Icon</b>
        <div class="reg-btns"><button class="endbtn" data-p="up-icon">Upload…</button>
          <button class="endbtn" data-p="ai-icon">✦ Make one with AI</button>
          ${icon?`<button class="endbtn" data-p="rm" data-n="${esc(icon.name)}">Remove</button>`:''}</div>
        ${icon?'':`<div class="reg-defaults"><span class="sub mut">Or pick one:</span>
          <div class="reg-def-row">${REG_PALETTES.map((pal,i)=>`<button class="reg-def" data-def="${i}" aria-label="Use this icon"><img src="${regDrawIcon(96,pal,mark)}" alt=""></button>`).join('')}</div></div>`}</div>
    </div>
    <div class="reg-pics-row">
      <div class="reg-shots">${shots.length?shots.map(m=>`<figure><img src="${src(m)}" alt="Picture of the app">
          <button class="reg-x" data-p="rm" data-n="${esc(m.name)}" aria-label="Remove this picture">×</button></figure>`).join('')
        :'<span class="mut">No pictures yet</span>'}</div>
      <div class="reg-pics-act"><b>Pictures of it working</b>
        <div class="reg-btns">${d.can_shoot?'<button class="endbtn" data-p="shots">Take them for me</button>':''}
          <button class="endbtn" data-p="up-shot">Upload…</button></div>
        <span class="sub mut">${d.can_shoot?'Bento tries the app in a hidden browser: an example, the views your AI picks, a phone and the widget, each with a caption.':'No browser here to photograph it, so upload your own.'} Up to ${d.max_shots}. A big picture is made smaller for you.</span></div>
    </div>
    <input type="file" id="rp-file" accept="image/png,image/jpeg,image/webp" hidden>
  </div>`;
  const file = box.querySelector('#rp-file');
  let role = 'icon';
  const after = r=>{ if(r.error) return toast(r.error,{kind:'err'}); const rep=document.getElementById('rp-rep');
    if(rep&&rep.querySelector('#rp-go')){ rep.innerHTML=regFootHTML('The pictures changed, so check it again.'); regFootWire() } regPicsPaint() };
  file.onchange = async()=>{ const f=file.files[0]; if(!f) return;
    let data; try{ data = await regFit(f, role, d.max_kb*1024) }catch(e){ return toast(e.message||String(e),{kind:'err'}) }
    after(await regCall('media/'+encodeURIComponent(item),{role, data})) };
  box.querySelectorAll('[data-def]').forEach(b=>b.onclick=async()=>{
    b.disabled=true;
    after(await regCall('media/'+encodeURIComponent(item),{role:'icon', data:regDrawIcon(512, REG_PALETTES[+b.dataset.def], mark)}));
  });
  box.querySelectorAll('[data-p]').forEach(b=>b.onclick=async()=>{
    const p=b.dataset.p;
    if(p==='up-icon'||p==='up-shot'){ role=p==='up-icon'?'icon':'shot'; file.value=''; file.click(); return }
    const old=b.textContent; b.disabled=true;
    if(p==='rm'){ let r; try{ r=await (await fetch('/api/store/registry/media/'+encodeURIComponent(item)+'/'+encodeURIComponent(b.dataset.n),{method:'DELETE'})).json() }catch(e){ r={error:'the server could not be reached'} } return after(r) }
    b.textContent = p==='shots'?'Trying it out, about a minute…':'Drawing it…';
    const r = await regCall('media/'+encodeURIComponent(item)+'/'+(p==='shots'?'shots':'icon'),{});
    b.disabled=false; b.textContent=old;
    if(r.why) toast(r.why,{kind:'warn'});
    if(r.error && p==='ai-icon') return toast('No image service answered, so no icon could be drawn. Pick one of the icons under it instead.',{kind:'warn'});
    after(r);
  });
}

/* A picture as it goes up: as it is when it's already small enough, otherwise drawn again at
   most REG_FIT_PX on its longest side (an icon REG_FIT_ICON) as WebP, or JPEG where the browser
   can't write WebP, a little lower in quality until it fits under `max`. A screenshot keeps its
   PNG when that fits. Read in the browser, so nothing large crosses to the server. */
var REG_FIT_PX = 2560, REG_FIT_ICON = 1024, REG_FIT_BYTES = 1536*1024;
function regReadURL(blob){ return new Promise((ok,no)=>{ const r=new FileReader(); r.onload=()=>ok(r.result); r.onerror=()=>no(new Error('that file could not be read')); r.readAsDataURL(blob) }) }
async function regFit(f, role, max){
  if(!/^image\/(png|jpeg|webp)$/.test(f.type||'')) throw new Error('that isn’t a PNG, JPEG or WebP picture');
  const most = role==='icon' ? REG_FIT_ICON : REG_FIT_PX;
  let bmp; try{ bmp = await createImageBitmap(f) }catch(e){ throw new Error('that picture could not be opened') }
  const big = Math.max(bmp.width, bmp.height);
  if(big<=most && f.size<=Math.min(max, REG_FIT_BYTES)){ bmp.close&&bmp.close(); return regReadURL(f) }
  const k = Math.min(1, most/big), c = document.createElement('canvas');
  c.width = Math.max(1, Math.round(bmp.width*k)); c.height = Math.max(1, Math.round(bmp.height*k));
  c.getContext('2d').drawImage(bmp, 0, 0, c.width, c.height); bmp.close&&bmp.close();
  const as = (type,q)=>new Promise(ok=>c.toBlob(ok, type, q));
  if(f.type==='image/png'){ const png = await as('image/png'); if(png && png.size<=REG_FIT_BYTES) return regReadURL(png) }
  for(const q of [.9,.82,.72,.6]){
    let b = await as('image/webp', q);
    if(!b || b.type!=='image/webp') b = await as('image/jpeg', q);
    if(b && b.size<=Math.min(max, REG_FIT_BYTES)) return regReadURL(b);
    if(b && q===.6 && b.size<=max) return regReadURL(b);
  }
  throw new Error('that picture is still too big after making it smaller');
}

/* The README and the disclaimer: the AI drafts, the publisher edits, both go inside the
   signed package. An empty disclaimer is published as the default one shown. */
async function regDocsPaint(){
  const box = document.getElementById('rp-docs'); if(!box) return;
  const kind = (document.getElementById('rp-kind')||{}).value, item = (document.getElementById('rp-item')||{}).value||'';
  if(kind==='dataset' && item) return regClaimsPaint(box, item);
  if(kind!=='app' || !item || item.startsWith('sample:')){ box.innerHTML=''; return }
  let d; try{ d = await (await fetch('/api/store/registry/docs/'+encodeURIComponent(item))).json() }catch(e){ d={error:'x'} }
  if(!box.isConnected) return;
  if(d.error){ box.innerHTML=''; return }
  box.innerHTML = `<div class="reg-pics reg-docs">
    <div class="reg-pics-h"><b>README and disclaimer</b>
      <span class="mut">They’re shown on its page. The disclaimer says it comes with no warranty and that you and Bento aren’t liable.</span></div>
    <label class="reg-doc"><span class="reg-doc-h"><b>README</b>
        <button class="endbtn" data-d="readme">✦ Draft with AI</button></span>
      <textarea id="rp-readme" rows="7" maxlength="20000" placeholder="What it does, how to use it, what it asks for. Markdown is fine.">${esc(d.readme||'')}</textarea></label>
    <label class="reg-doc"><span class="reg-doc-h"><b>Disclaimer</b>
        <button class="endbtn" data-d="disclaimer">✦ Draft with AI</button></span>
      <textarea id="rp-disclaimer" rows="5" maxlength="4000">${esc(d.disclaimer||d.default_disclaimer||'')}</textarea></label>
    ${d.bento_terms?`<p class="reg-terms"><b>Always added under it:</b> ${esc(d.bento_terms)}</p>`:''}
  </div>`;
  const save = async which=>{
    const v = document.getElementById('rp-'+which).value;
    await fetch('/api/store/registry/docs/'+encodeURIComponent(item),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({[which]:v})});
    const rep=document.getElementById('rp-rep'); if(rep&&rep.querySelector('#rp-go')){ rep.innerHTML=regFootHTML('The words changed, so check it again.'); regFootWire() }
  };
  ['readme','disclaimer'].forEach(w=>{ document.getElementById('rp-'+w).onchange = ()=>save(w) });
  box.querySelectorAll('[data-d]').forEach(b=>b.onclick=async e=>{
    e.preventDefault(); const w=b.dataset.d, old=b.textContent; b.disabled=true; b.textContent='Drafting…';
    const r = await regCall('docs/'+encodeURIComponent(item)+'/draft',{which:w});
    b.disabled=false; b.textContent=old;
    const ta=document.getElementById('rp-'+w);
    if(r.error){ toast(r.error,{kind:'err'}); if(r.fallback&&!ta.value.trim()) ta.value=r.fallback; return }
    ta.value = r.text; save(w); toast((w==='readme'?'README':'Disclaimer')+' drafted'+(r.by?' by '+r.by:'')+'. Read it and change what you like.');
  });
}

async function regCheck(){
  const el = document.getElementById('rp-rep');
  if(!el || !document.getElementById('rp-kind')) return;
  const {kind, item, lic: licence} = regPubSel();
  if(!item){ el.innerHTML = regFootHTML('Choose what to publish first.'); regFootWire(); return }
  if(!licence && kind!=='dataset'){ el.innerHTML = regFootHTML('Choose the licence it’s shared under first.'); regFootWire(); return }
  const words = kind==='app' ? 'Reading it for anything secret or personal, and asking your AI to review its security. That can take a minute or two'
    : 'Reading it for anything secret or personal';
  el.innerHTML = `<div class="reg-pubfoot"><p class="mut" id="rp-wait">${words}…</p></div>`;
  el.scrollIntoView({block:'nearest'});
  const t0 = Date.now(), tick = setInterval(()=>{ const w=document.getElementById('rp-wait');
    if(!w) return clearInterval(tick); w.textContent = `${words}… ${Math.round((Date.now()-t0)/1000)}s` }, 1000);
  const asked = {kind, item, lic: licence};
  const rep = await regCall('report',{kind, item, licence, people_licences: regPeopleLicences()});
  clearInterval(tick);
  // the choice may have moved while it was read: a report for something else is not shown
  const now = regPubSel();
  if(now.kind!==asked.kind || now.item!==asked.item || (now.lic!==asked.lic && kind!=='dataset')) return;
  REG.rep = rep; REG.repFor = asked;
  regRepShow(rep, kind, item);
}

/* The report and the form under it: drawn after a check, and again when the window is drawn
   again with the same choice. */
function regRepShow(rep, kind, item){
  const el = document.getElementById('rp-rep'); if(!el) return;
  if(rep.error && !rep.report){ REG.rep = null; el.innerHTML = `<div class="ghint" style="border-color:var(--err)">${esc(rep.error)}</div>` + regFootHTML(); regFootWire(); return }
  const r = rep.report || rep;
  const next = regUpdNext(rep);
  r.changes = rep.changes; r.latest = rep.latest;
  // what the check found in an app can be fixed in App Studio, where it shows in Problems (26d)
  const found = kind==='app' && !String(item).startsWith('sample:') ? regFindings(r).length : 0;
  const fixRow = found ? `<div class="reg-fixrow"><span class="grow">${found===1?'One finding':found+' findings'} to look at.
      App Studio lists them by line and can fix them for you.</span>
      <button class="pact" id="rp-fix">Fix these in App Studio</button></div>` : '';
  el.innerHTML = regReportHTML(r) + fixRow + regLicenceHTML(rep.licence, 'Shared under') + regLicenceNotesHTML(rep) + (r.ok ? `<div class="reg-form reg-meta-form">
      <label>Address<input id="rp-slug" value="${esc(rep.slug||'')}" maxlength="64"></label>
      ${rep.taken?`<p class="sub wide reg-hint">${esc(rep.taken.by)} already publishes ${esc(kind)}/${esc(rep.taken.slug)}, so yours goes out at its own address.</p>`:''}
      ${rep.offer&&rep.offer.fork?`<p class="sub wide reg-hint">This came from ${esc(rep.offer.from)}'s app/${esc(rep.offer.from_slug)}. Only ${esc(rep.offer.from)} can publish to that listing, so yours goes out under your name at its own address.</p>`:''}
      <label>Version<input id="rp-ver" value="${esc(next)}" maxlength="20"></label>
      <label class="wide">One line on what it does<input id="rp-sum" maxlength="280" value="${esc(rep.summary||'')}"></label>
      <label class="wide">What changed${rep.latest?` since ${esc(rep.latest)}`:''}<textarea id="rp-notes" rows="4" maxlength="2000">${esc(regUpdNotesStart(rep))}</textarea></label>
    </div>
    ${r.warnings.length?`<label class="reg-ack"><input type="checkbox" id="rp-ok"><span>I’ve read the personal details marked ! and they’re fine to share</span></label>`:''}
    <div class="prow"><span class="mut grow">Anyone will be able to download it from bentoboxos.com.</span>
      <button class="save" id="rp-go" ${r.warnings.length?'disabled':''}>Publish ${esc(kind)}</button></div>` : '');
  const fx = document.getElementById('rp-fix'); if(fx) fx.onclick = ()=>regFixInStudio(item, r);
  const ok = document.getElementById('rp-ok'), go = document.getElementById('rp-go');
  if(ok) ok.onchange = ()=>{go.disabled = !ok.checked};
  if(go) go.onclick = regPublish;
  regUpdNotesDraft(rep);
}

function regBump(v){ const p = String(v).split('.').map(n=>parseInt(n,10)||0); while(p.length<3)p.push(0); p[2]++; return p.join('.') }

async function regPublish(){
  const rep = REG.rep; if(!rep) return;
  const go = document.getElementById('rp-go'); go.disabled = true; go.textContent = 'Publishing…';
  const d = await regCall('publish',{ack:rep.ack, slug:document.getElementById('rp-slug').value.trim(),
    version:document.getElementById('rp-ver').value.trim(), name:rep.name,
    summary:document.getElementById('rp-sum').value.trim(), notes:document.getElementById('rp-notes').value.trim(),
    understood:!!(document.getElementById('rp-ok')||{}).checked});
  if(d.error){ go.disabled=false; go.textContent='Publish '+(REG.repFor&&REG.repFor.kind||''); return toast(d.error,{kind:'err'}) }
  const rep_el = document.getElementById('rp-rep');
  if(!rep_el){                       // the window was closed while it was being sent
    REG.rep = null; regSearch();
    return toast(d.held?`Sent ${d.kind}/${d.slug}. The registry is holding it for review`:`Published ${d.kind}/${d.slug} ${d.version}`,{kind:d.held?'warn':'ok'});
  }
  const page = `https://bentoboxos.com/registry/${encodeURIComponent(d.kind)}/${encodeURIComponent(d.slug)}/`;
  const badge = `<a href="${page}"><img src="https://bentoboxos.com/assets/img/get-it-on-bento.svg" alt="Get ${rep.name||d.slug} on Bento" height="40"></a>`;
  // the registry reviews every push itself, an update by what it changes; a serious finding holds it
  const rv = d.review||{};
  const finds = (rv.findings||[]).map(f=>`<div class="reg-f ${f.severity==='high'?'bad':'warn'}"><b aria-hidden="true">${f.severity==='high'?'✗':'!'}</b>
      <span>${f.line?`line ${esc(f.line)}: `:''}${esc(f.note)}</span></div>`).join('');
  if(d.held){
    rep_el.innerHTML = `<div class="ghint reg-held"><b>⏸ Sent ${esc(d.kind)}/${esc(d.slug)} ${esc(d.version)}, held for review</b>
      <p class="sub">${esc(d.held_why||rv.summary||'')}</p>${finds}
      <p class="sub mut">It isn't listed or downloadable until the registry's admins release it, and its page keeps
      showing the version before. Reviewed by ${esc(rv.model||'the registry')}${rv.delta&&rv.delta.against?`, by what changed since ${esc(rv.delta.against)}`:''}.</p></div>`;
    REG.rep = null; regPubLists(); regSearch(); return;
  }
  const said = rv.verdict==='pass' ? `The registry's review (${esc(rv.model||'')}) checked ${rv.delta&&rv.delta.against?'the changes since '+esc(rv.delta.against):'it'} and found nothing to hold.`
    : rv.verdict==='concerns' ? `The registry's review (${esc(rv.model||'')}) has notes, shown on its page:`
    : rv.verdict==='unchecked' ? `The registry couldn't review it this time (${esc(rv.why||'')}), so it is listed as not reviewed.` : '';
  rep_el.innerHTML = `<div class="ghint reg-done">✓ Published <b>${esc(d.kind)}/${esc(d.slug)} ${esc(d.version)}</b> as ${esc(d.publisher)}.
    ${said?`<p class="sub">${said}</p>${rv.verdict==='concerns'?finds:''}`:''}
    <a href="${esc(page)}" target="_blank" rel="noopener">See its page on bentoboxos.com</a>
    ${d.media_note?`<p class="sub reg-hint">${esc(d.media_note)}</p>`:''}
    <div class="reg-share"><b>Share it</b><span class="sub mut">Put this badge on your site or in your repo's README. It links people straight to it.</span>
      <pre class="reg-pre" id="rp-badge">${esc(badge)}</pre><button class="endbtn" id="rp-badge-copy">Copy</button></div></div>`;
  const cb=document.getElementById('rp-badge-copy'); if(cb) cb.onclick=()=>{ try{navigator.clipboard.writeText(badge); cb.textContent='Copied'}catch(e){} };
  REG.rep = null; regPubLists(); regSearch();
}


/* ---- datasets: the claims a publisher makes, asked one by one ----
   Asked for as "it is very important to ask and say the claims of the data and the data licence,
   also disclaimer". Every answer is saved as it changes (PUT), the check signs what was saved, and
   the server refuses a dataset whose claims aren't complete (datapublish.problems). */
function regSel(id, map, cur, blank){
  return `<select id="${id}"><option value="">${esc(blank)}</option>${Object.entries(map||{}).map(([k,v])=>
    `<option value="${esc(k)}"${k===cur?' selected':''}>${esc(v)}</option>`).join('')}</select>`;
}
async function regClaimsPaint(box, item){
  let d; try{ d = await (await fetch('/api/store/registry/dataset/'+encodeURIComponent(item))).json() }catch(e){ d={error:'x'} }
  if(!box.isConnected) return;
  if(d.error){ box.innerHTML = `<p class="sub mut">${esc(d.error)}</p>`; return }
  const c = d.claims||{}, ch = d.choices||{};
  box.innerHTML = `<div class="reg-pics reg-docs reg-claims">
    <div class="reg-pics-h"><b>What you claim about this data</b>
      <span class="mut">Shown on its page as your claims. Bento can't check where data came from or who owns it, so these are yours to get right.</span></div>
    <div class="reg-claim-grid">
      <label>Where it came from ${regSel('dc-origin', ch.origin, c.origin, 'Choose…')}</label>
      <label class="dc-model">AI model that wrote it<input id="dc-model" value="${esc(c.model||'')}" maxlength="120" placeholder="e.g. claude-fable-5-2"></label>
      <label class="dc-src">Public source<input id="dc-source" value="${esc(c.source||'')}" maxlength="300" placeholder="its address"></label>
      <label class="dc-src">The source's licence ${regSel('dc-srclic', ch.licence, c.source_licence, "Not known")}</label>
      <label>Personal data ${regSel('dc-personal', ch.personal, c.personal, 'Choose…')}</label>
      <label>How it was checked ${regSel('dc-checked', ch.checked, c.checked, 'Choose…')}</label>
      <label>Licence you share it under ${regSel('dc-licence', ch.licence, c.licence, 'Choose…')}</label>
      <label>Tags<input id="dc-tags" value="${esc((d.tags||[]).join(', '))}" placeholder="${esc((ch.tags||[]).slice(0,5).join(', '))}"></label>
    </div>
    <label class="reg-doc"><b>What it's for</b><input id="dc-use" value="${esc(c.intended_use||'')}" maxlength="400" placeholder="One sentence"></label>
    <label class="reg-doc"><b>What it doesn't do well</b><input id="dc-limits" value="${esc(c.limits||'')}" maxlength="600" placeholder="Known gaps, bias, small size…"></label>
    <label class="reg-tick"><input type="checkbox" id="dc-rights"${c.rights?' checked':''}> I have the right to share this data under the licence I chose.</label>
    <p class="sub" id="dc-problems"></p>
    <label class="reg-doc"><span class="reg-doc-h"><b>README</b></span>
      <textarea id="dc-readme" rows="5" maxlength="20000" placeholder="What's in it, how it was made, how to use it. Markdown is fine.">${esc(d.readme||'')}</textarea></label>
    <label class="reg-doc"><span class="reg-doc-h"><b>Disclaimer</b></span>
      <textarea id="dc-disclaimer" rows="5" maxlength="4000">${esc(d.disclaimer||d.default_disclaimer||'')}</textarea></label>
    ${d.bento_terms?`<p class="reg-terms"><b>Always added under it:</b> ${esc(d.bento_terms)}</p>`:''}
  </div>`;
  const v = id=>{ const e=box.querySelector('#'+id); return e ? (e.type==='checkbox'?e.checked:e.value) : '' };
  const shape = ()=>{
    const o = v('dc-origin');
    box.querySelectorAll('.dc-model').forEach(e=>e.hidden = o!=='ai-generated' && o!=='mixed');
    box.querySelectorAll('.dc-src').forEach(e=>e.hidden = o!=='public-source' && o!=='mixed');
  };
  const save = async ()=>{
    shape();
    const r = await fetch('/api/store/registry/dataset/'+encodeURIComponent(item),{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({claims:{origin:v('dc-origin'), model:v('dc-model'), source:v('dc-source'), source_licence:v('dc-srclic'),
        personal:v('dc-personal'), checked:v('dc-checked'), licence:v('dc-licence'), intended_use:v('dc-use'), limits:v('dc-limits'),
        rights:v('dc-rights')}, tags:v('dc-tags'), readme:v('dc-readme'), disclaimer:v('dc-disclaimer')})}).then(x=>x.json()).catch(()=>({}));
    const pr = box.querySelector('#dc-problems');
    if(pr) pr.textContent = (r.problems||[]).length ? 'Still to answer: '+r.problems.join('; ')+'.' : 'All the claims are answered.';
    if(pr) pr.className = 'sub '+((r.problems||[]).length?'reg-bad':'mut');
    // a check made before this answer is about other claims: a report of either kind goes back to the footer
    const rep=document.getElementById('rp-rep');
    if(changed && rep && rep.querySelector('.reg-rep')){ rep.innerHTML=regFootHTML('The claims changed, so check it again.'); regFootWire() }
  };
  let changed = false;
  box.querySelectorAll('select,input,textarea').forEach(e=>e.onchange = ()=>{ changed = true; save() });
  shape(); save();
}
function regDatasetPreviewHTML(p){
  const rows = (p.sample||[]).map(r=>`<tr><td>${esc(String(r.prompt||'').slice(0,160))}</td><td>${esc(String(r.response||'').slice(0,160))}</td></tr>`).join('');
  return `<div class="reg-claims-shown">
      <p><b>${esc(p.name||'')}</b> · ${esc(String(p.count||0))} rows${(p.tags||[]).length?' · '+(p.tags||[]).map(t=>'#'+esc(t)).join(' '):''}</p>
      ${p.description?`<p class="sub">${esc(p.description)}</p>`:''}
      <b>What the publisher claims</b>
      <ul>${(p.claims_words||[]).map(w=>`<li>${esc(w)}</li>`).join('')}</ul>
      <p class="sub mut">These are the publisher's words. Bento checked the file for secrets and personal details, not where the data came from.</p>
      ${rows?`<div class="reg-sample"><table><thead><tr><th>Prompt</th><th>Response</th></tr></thead><tbody>${rows}</tbody></table></div>`:''}
      ${p.disclaimer?`<p class="sub">${esc(p.disclaimer)}</p>`:''}
      <label class="reg-tick"><input type="checkbox" id="reg-acc"> I'll use it under its licence${p.claims&&p.claims.licence?' ('+esc(p.claims.licence)+')':''}.</label>
    </div>`;
}


/* ---- companies: a whole company, its look, and a licence for every person in it ----
   Asked for as "allow the exports of the companies itself … all these agents and companies have to
   have their own set of licenses, and the look and feel of it" (companypack.py). Publishing asks the
   company's licence above and each person's here ("Same as the company" unless changed); getting one
   shows the office it comes with, every person with their face and licence, and what lands switched off. */
function regPeoplePaint(can){
  const box = document.getElementById('rp-people'); if(!box) return;
  const k = (document.getElementById('rp-kind')||{}).value, v = (document.getElementById('rp-item')||{}).value;
  if(k!=='company'){ box.innerHTML = ''; return }
  const row = (can.company||[]).find(x=>x.id===v);
  if(!row){ box.innerHTML = ''; return }
  const opts = (cur)=>`<option value="">Same as the company</option>`+(can.licences||[]).map(l=>
    `<option value="${esc(l.id)}" ${cur===l.id?'selected':''}>${esc(l.name)}</option>`).join('');
  const by = {};
  for(const p of row.people||[]) (by[p.department]=by[p.department]||[]).push(p);
  box.innerHTML = `<details class="reg-people" ${Object.values(by).flat().some(p=>p.licence)?'open':''}>
      <summary>Each person’s licence <span class="sub mut">${(row.people||[]).length} people, the company’s licence unless you choose another</span></summary>
      ${Object.entries(by).map(([dep, ppl])=>`<div class="reg-people-dep"><b>${esc(dep)}</b>
        ${ppl.map(p=>`<label class="reg-person"><span>${avatarImg(p.name,'reg-co-face')}<span>${esc(p.name)}</span></span>
          <select data-person="${esc(p.name)}">${opts(p.licence||'')}</select></label>`).join('')}</div>`).join('')}
    </details>`;
  box.querySelectorAll('select[data-person]').forEach(s=>s.onchange=()=>{
    if(REG.rep){ const r=document.getElementById('rp-rep'); REG.rep=null; if(r){ r.innerHTML = regFootHTML('A licence changed, so check it again.'); regFootWire() } }
  });
}
function regPeopleLicences(){
  const out = {};
  document.querySelectorAll('#rp-people select[data-person]').forEach(s=>{ if(s.value) out[s.dataset.person] = s.value });
  return out;
}
function regCompanyShownHTML(rep){
  if(rep.kind!=='company' || !(rep.people||[]).length) return '';
  return `<div class="reg-needs"><b>Who goes with it, and under which licence</b>
    <ul class="reg-co-lics">${rep.people.map(p=>`<li><span>${esc(p.name)} <span class="mut">${esc(p.department)}</span></span>
      <span class="reg-lic-kind" title="${esc(p.licence.words||'')}">${esc(p.licence.id||'no licence')}</span></li>`).join('')}</ul>
    ${(rep.licence_mix||[]).map(w=>`<p class="sub">${esc(w)}</p>`).join('')}
    <p class="sub mut">Their souls, tools, looks and the office’s look go with it. Memories, chats, models, folders and permissions don’t.</p></div>`;
}
/* The office a company comes with, drawn from its own style's colours: the floor, the wall, the accent. */
function regCompanyLookHTML(lk){
  const fl = lk.floor||[], bits = [lk.look_label, lk.setting_label, lk.pet && lk.pet!=='none' ? 'a '+lk.pet : '',
    (lk.decor||[]).length ? (lk.decor||[]).join(', ') : ''].filter(Boolean);
  return `<div class="reg-co-look" style="--fl1:${esc(fl[0]||'#64748b')};--fl2:${esc(fl[1]||fl[0]||'#475569')};--wall:${esc(lk.wall||'#1e293b')};--acc2:${esc(lk.accent||'#22d3ee')}">
      <div class="reg-co-scene" aria-hidden="true"><i></i><i></i><i></i></div>
      <div class="reg-co-look-t"><b>${esc(lk.style_label||lk.style)}</b><span>${esc(lk.style_blurb||'')}</span>
        <span class="mut">${esc(bits.join(' · '))}</span></div></div>`;
}
function regCompanyGet(d, it, out, head){
  const pv = d.preview||{};
  const mix = pv.licences||{};
  const deps = (pv.departments||[]).map(dep=>`<div class="reg-co-dep" style="--dep:${esc(dep.hex||'#64748b')}">
      <div class="reg-co-dep-h"><b>${esc(dep.name)}</b>${dep.reports_to?`<span class="mut">reports to ${esc(dep.reports_to)}</span>`:''}</div>
      ${dep.about?`<p class="sub">${esc(dep.about)}</p>`:''}
      <ul>${dep.people.map(p=>`<li>${avatarRecipeImg(p.face||p.look,'reg-co-face',p.name)}
        <span class="reg-co-who"><b>${p.lead?'★ ':''}${esc(p.name)}</b><span class="mut">${esc(p.title)}</span></span>
        <span class="reg-lic-kind" title="${esc(p.licence.words||'')}">${esc(p.licence.id||'no licence')}</span></li>`).join('')}</ul></div>`).join('');
  const work = pv.work||{};
  const ms = (work.missions||[]).map(m=>`<li>${esc(m.title)} <span class="mut">${esc(m.department)}, ${esc(m.when)}, off</span></li>`).join('');
  const notes = [...(mix.words||[]), ...(pv.notes||[]), ...(pv.dropped||[]).map(x=>'Left out: '+x)];
  out.innerHTML = `<div class="ghint">${head}${regReportHTML(d.local,'Checked again here')}
    <div class="reg-co">
      <div class="reg-co-h"><b>${esc(pv.company&&pv.company.name||d.name||'')}</b>
        ${pv.company&&pv.company.about?`<span>${esc(pv.company.about)}</span>`:''}
        ${pv.company&&pv.company.objective?`<span class="mut">Objective: ${esc(pv.company.objective)}</span>`:''}
        <span class="mut">${esc(String(pv.people||0))} people in ${esc(String(pv.desks||0))} departments${pv.missions?`, ${esc(String(pv.missions))} missions`:''}</span></div>
      ${pv.look?regCompanyLookHTML(pv.look):''}
      <div class="reg-co-deps">${deps}</div>
      ${ms?`<div class="reg-needs"><b>Its missions</b><ul>${ms}</ul></div>`:''}
      ${notes.length?`<div class="reg-lic-notes"><ul>${notes.map(x=>`<li>${esc(x)}</li>`).join('')}</ul></div>`:''}
      <p class="sub">${esc(pv.lands||'')}</p>
      ${pv.fits?`<label class="reg-tick"><input type="checkbox" id="reg-acc"> I’ll use this company and each person in it under their licences.</label>
      <div class="prow"><span class="mut grow">It opens as a new company. The one you have now is kept as it is.</span>
        <button class="save" id="reg-inst">Add this company</button></div>`:''}
    </div></div>`;
  const b = out.querySelector('#reg-inst');
  if(b) b.onclick = async()=>{
    const acc = out.querySelector('#reg-acc');
    if(!acc.checked) return toast('Tick that you’ll use them under their licences first',{kind:'warn'});
    b.disabled = true; b.textContent = 'Adding…';
    const r = await regCall('install',{sha256:d.sha256, accept_licence:true});
    if(r.error){ b.disabled = false; b.textContent = 'Add this company'; return toast(r.error,{kind:'err'}) }
    toast('Added '+r.installed);
    // kept, not written into `out`: the install's own broadcasts repaint the Store while this
    // request is in flight, and the box captured before the await is gone by now
    REG.coDone = {r, at: Date.now()};
    regCoDonePaint(); regUpdDone(it);
  };
}
function regCoDonePaint(){
  const d = REG.coDone, out = document.getElementById('reg-get');
  if(!d || !out) return;
  if(Date.now() - d.at > 120000){ REG.coDone = null; return }
  const r = d.r;
  out.innerHTML = `<div class="ghint reg-done">✓ Added ${esc(r.installed)}.${r.try?` <span class="sub">${esc(r.try)}</span>`:''}
    <div class="prow"><button class="pact" id="reg-co-office">Open its Office</button></div></div>`;
  out.querySelector('#reg-co-office').onclick = ()=>{ REG.coDone = null; openApp('office') };
}

/* ---- scenes: a World somebody designed, as data ----
   Asked for as "I should be able to create scenes and publish the scenes to registry" (scenepack.py).
   A scene is one World: a setting, its look, the feelings it names. Every part is a choice from
   lists Bento already draws, so nothing in a scene runs. Getting one adds it to the World's list
   as a new world; it never replaces one of yours and never opens by itself. Drawn with the
   server's own sentences and a strip of the scene's colours, read from the closed set. */
var REG_SCENE_SKY = {natural:'#7fb2d9', rose:'#e79ab0', violet:'#8f7fd6', teal:'#3fb7b0', gold:'#e4b454', storm:'#5b6472'};
var REG_SCENE_ACC = {red:'#d8483f', amber:'#e59a2e', gold:'#e2c044', blue:'#4a86e0', violet:'#8a63d2', green:'#4aa66a', white:'#f1efe8'};
var REG_SCENE_WATER = {teal:'#2f9c98', blue:'#3d78c9', jade:'#3f9a78', violet:'#6d58b8', amber:'#c98b3a', ink:'#2a3246'};
var REG_SCENE_NIGHT = {dawn:.25, day:0, dusk:.4, night:.7, live:.15};
function regSceneStripHTML(pv){
  const sc = pv.scene||{}, dark = REG_SCENE_NIGHT[sc.time]||0;
  const sky = REG_SCENE_SKY[sc.sky]||REG_SCENE_SKY.natural, acc = REG_SCENE_ACC[sc.accent]||REG_SCENE_ACC.amber,
        water = REG_SCENE_WATER[sc.water]||REG_SCENE_WATER.teal;
  return `<div class="reg-scene-strip" aria-hidden="true" style="--sky:${sky};--acc2:${acc};--water:${water};--dark:${dark}">
    <i class="rs-sky"></i><i class="rs-lamp"></i><i class="rs-lamp b"></i><i class="rs-lamp c"></i><i class="rs-ground"></i></div>`;
}
function regSceneShownHTML(rep){
  if(rep.kind==='town' && (rep.town_words||[]).length) return `<div class="reg-needs"><b>What its page will say</b>
    <ul>${rep.town_words.map(w=>`<li>${esc(w)}</li>`).join('')}</ul></div>`;
  if(rep.kind==='reel' && (rep.reel_words||[]).length) return `<div class="reg-needs"><b>What its page will say</b>
    <ul>${rep.reel_words.map(w=>`<li>${esc(w)}</li>`).join('')}</ul><p class="sub mut">Your pictures, clips, songs and name stay here.</p></div>`;
  if(rep.kind!=='scene' || !(rep.scene_words||[]).length) return '';
  return `<div class="reg-needs"><b>What its page will say</b>
    <ul>${rep.scene_words.map(w=>`<li>${esc(w)}</li>`).join('')}</ul>
    <p class="sub mut">Only the scene travels. What happened in it here stays here.</p></div>`;
}
function regSceneGet(d, it, out, head){
  const pv = d.preview||{};
  const can = it.update || pv.fits;
  out.innerHTML = `<div class="ghint">${head}${regReportHTML(d.local,'Checked again here')}
    <div class="reg-scene">${regSceneStripHTML(pv)}
      <div class="reg-scene-t"><b>${esc(pv.name||d.name||'')}</b><span class="mut">${esc(pv.kit_name||'')}</span>
        ${pv.blurb?`<span>${esc(pv.blurb)}</span>`:''}</div>
      <ul class="reg-scene-w">${(pv.words||[]).filter(w=>!/^Feelings:/.test(w)).map(w=>`<li>${esc(w)}</li>`).join('')}</ul>
      <div class="reg-scene-e">${(pv.emotions||[]).map(e=>`<span>${esc(e.emoji)} ${esc(e.name)}</span>`).join('')}</div>
      ${pv.question?`<p class="sub">It asks you: ${esc(pv.question)}</p>`:''}
    </div>
    ${pv.renamed&&!it.update?`<p class="sub">You have a world by that name already, so it arrives as ${esc(pv.name)}.</p>`:''}
    ${(pv.dropped||[]).length?`<p class="sub">Left out, because this Bento can’t draw it: ${esc(pv.dropped.join('; '))}.</p>`:''}
    <p class="sub mut">${it.update?'This replaces the scene you got from this listing. What happened in that world is kept.'
      :'It joins the World’s list as a new world. Yours are kept, and nothing opens by itself.'}</p>
    <div class="prow">${can?`<button class="save" id="reg-inst">${it.update?'Update the scene':'Add the scene'}</button>`
      :`<span class="mut">${esc(pv.why_not||'It can’t be added here.')}</span>`}</div></div>`;
  const b = out.querySelector('#reg-inst');
  if(b) b.onclick = async()=>{
    b.disabled = true;
    const r = await regCall('install',{sha256:d.sha256, update:!!it.update});
    if(r.error){ b.disabled = false; return toast(r.error,{kind:'err'}) }
    regUpdDone(it);
    const w = r.world||{};
    out.innerHTML = `<div class="ghint"><b>${r.updated?'Updated':'Added'} ${esc(w.name||'the scene')}</b>
      <p class="sub">It’s in the World’s list now.</p>
      <div class="prow"><span class="grow"></span><button class="pact" id="reg-scene-open">Open it on this desktop</button></div></div>`;
    const o = out.querySelector('#reg-scene-open');
    if(o) o.onclick = ()=>regSceneOpen(w.id);
  };
}
/* ---- towns and looks (townkit.py) ----
   A town somebody built, or only how it looks (a skin). Getting one puts it on the Towns list,
   under its own name; opening it is the person's tap. The picture is the Towns sheet's own. */
function regTownGet(d, it, out, head){
  const pv = d.preview||{}, can = it.update || pv.fits;
  out.innerHTML = `<div class="ghint">${head}${regReportHTML(d.local,'Checked again here')}
    <div class="reg-scene"><div class="tw-pic reg-town-pic">${twPic(pv.place||{})}</div>
      <div class="reg-scene-t"><b>${esc(pv.name||d.name||'')}</b>${pv.blurb?`<span>${esc(pv.blurb)}</span>`:''}</div>
      <ul class="reg-scene-w">${(pv.words||[]).map(w=>`<li>${esc(w)}</li>`).join('')}</ul></div>
    ${pv.renamed&&!it.update?`<p class="sub">You have a town by that name already, so it arrives as ${esc(pv.name)}.</p>`:''}
    ${(pv.dropped||[]).length?`<p class="sub">Left out, because this Bento can’t draw it: ${esc(pv.dropped.join('; '))}.</p>`:''}
    <p class="sub mut">${it.update?'This replaces the one you got from this listing. The town you are in stays as it is until you open it again.'
      :'It joins your Towns list. The town you are in stays as it is until you open this one.'}</p>
    <div class="prow">${can?`<button class="save" id="reg-inst">${it.update?'Update it':'Add it to my towns'}</button>`:`<span class="mut">${esc(pv.why_not||'It can’t be added here.')}</span>`}</div></div>`;
  const b = out.querySelector('#reg-inst');
  if(b) b.onclick = async()=>{
    b.disabled = true;
    const r = await regCall('install',{sha256:d.sha256, update:!!it.update});
    if(r.error){ b.disabled = false; return toast(r.error,{kind:'err'}) }
    regUpdDone(it);
    const t = r.town||{};
    out.innerHTML = `<div class="ghint"><b>${r.updated?'Updated':'Added'} ${esc(t.name||'the town')}</b><p class="sub">It’s on your Towns list now.</p>
      <div class="prow"><span class="grow"></span><button class="pact" id="reg-town-open">${t.skin?'Wear it':'Open it'}</button></div></div>`;
    const o = out.querySelector('#reg-town-open');
    if(o) o.onclick = async()=>{ await twOpen('towns'); const row = TW.shelf&&TW.shelf.towns.find(x=>x.id===t.id); if(TW.el&&row) twUse(row) };
  };
}
/* ---- looks for reels (reelstyle.py) ----
   A style somebody made for reels, playing here on its own lines before it is taken. It joins the looks in the Reels room. */
function regReelGet(d, it, out, head){
  const pv = d.preview||{}, can = it.update || pv.fits;
  out.innerHTML = `<div class="ghint">${head}${regReportHTML(d.local,'Checked again here')}
    <div class="reg-scene reg-reelcard"><canvas class="reg-reel" aria-hidden="true"></canvas>
      <div class="reg-scene-t"><b>${esc(pv.name||d.name||'')}</b>${pv.style&&pv.style.line?`<span>${esc(pv.style.line)}</span>`:''}</div>
      <ul class="reg-scene-w">${(pv.words||[]).map(w=>`<li>${esc(w)}</li>`).join('')}</ul></div>
    ${pv.renamed&&!it.update?`<p class="sub">You have a style by that name already, so it arrives as ${esc(pv.name)}.</p>`:''}
    ${(pv.dropped||[]).length?`<p class="sub">Left out, because this Bento can’t draw it: ${esc(pv.dropped.join('; '))}.</p>`:''}
    <p class="sub mut">${it.update?'This replaces the one you got from this listing. Your name for it stays.':'It joins the looks in the Reels room. Yours are kept.'}${pv.example?' It brings a reel to start from.':''}</p>
    <div class="prow">${can?`<button class="save" id="reg-inst">${it.update?'Update it':'Add it to my looks'}</button>`:`<span class="mut">${esc(pv.why_not||'It can’t be added here.')}</span>`}</div></div>`;
  const cv = out.querySelector('.reg-reel');
  if(cv && pv.style){
    const row = {id:'demo', reel:{...REEL_DEMO.reel, ...(pv.example||{}), look:'preview', accent:''}};
    REELS.styles = [...(REELS.styles||[]).filter(x=>x.id!=='preview'), {...pv.style, id:'preview'}];
    const P = reelPlayer(cv, row, {look:'preview', small:true, loop:true});
    P.load().then(()=>{ if(P.R){ P.t = P.R.still(0); P.draw(); if(!stageReduced()) P.play() } }).catch(()=>{}).finally(()=>{ REELS.styles = (REELS.styles||[]).filter(x=>x.id!=='preview') });
  }
  const b = out.querySelector('#reg-inst');
  if(b) b.onclick = async()=>{
    b.disabled = true;
    const r = await regCall('install',{sha256:d.sha256, update:!!it.update});
    if(r.error){ b.disabled = false; return toast(r.error,{kind:'err'}) }
    regUpdDone(it); REELS.list = null;
    out.innerHTML = `<div class="ghint"><b>${r.updated?'Updated':'Added'} ${esc((r.style||{}).name||'the style')}</b><p class="sub">It’s with the looks in the Reels room now.</p>
      <div class="prow"><span class="grow"></span><button class="pact" id="reg-reel-open">${r.reel?'Open its reel':'Open the Reels room'}</button></div></div>`;
    const o = out.querySelector('#reg-reel-open');
    if(o) o.onclick = async()=>{ if(r.reel) return reelOpen(r.reel, (r.style||{}).id); REELS.cur = null; STAGE.tab = 'reels'; openApp('stage'); if(typeof stagePaint==='function') stagePaint() };
  };
}
/* The registry's towns, from the Towns sheet. */
function regTownBrowse(){ REG.kind = 'town'; REG.q = ''; STORE_TAB = 'registry'; if(typeof winsOf==='function' && winsOf('store').length){ openApp('store'); refreshApp('store') } else openApp('store') }
/* Open a world on the desktop in front: the World scene, on that world. The person's tap. */
function regSceneOpen(id){
  if(!id) return;
  try{ worldSetId(id) }catch(e){}
  try{
    if(typeof immersiveSceneNow==='function' && immersiveSceneNow()==='world' && typeof WORLD!=='undefined' && WORLD.on) worldGo(id);
    else setImmersiveScene('world');
  }catch(e){}
  if(typeof minimiseAll==='function') try{ minimiseAll() }catch(e){}
}
