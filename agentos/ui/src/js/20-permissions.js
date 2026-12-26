/* ================= Permissions: what your agents may do, and what they did =================
   This file holds the state, what each button does, and the consent screen (showConsent), which many
   other files open. The pages are on the kit: 20a (the first page, rules, apps, what was stopped),
   20b (how a request is decided), 20c (who may do what), 19a (what happened).
   TUI: `bento grants`, `bento audit`. SUI: the same page.
   `var`: 04-wm.js reads PERM before this file has run. */
var PERM={tab:'home',sel:null,q:'',showRevoked:false,grants:[],apps:[],opts:{principals:[],actions:[],resources:{}},att:null,held:[],qhistory:[],appr:null,sum:null,lately:[],w:null};
function globMatch(pat,val){pat=(pat==null||pat==='')?'*':String(pat);
  return new RegExp('^'+pat.split('*').map(s=>s.replace(/[.+?^${}()|[\]\\]/g,'\\$&')).join('.*')+'$').test(val||'')}

/* everybody the gate knows here, each with the rules that are about them */
function permPrincipals(){
  const map=new Map();
  (PERM.opts.principals||[]).forEach(p=>map.set(p.kind+':'+p.id,{...p,label:p.label||p.id||p.kind}));
  PERM.grants.forEach(g=>{if(g.principal_kind==='user')return;
    const k=g.principal_kind+':'+(g.principal_id||'');
    if(!map.has(k))map.set(k,{kind:g.principal_kind,id:g.principal_id||'',label:permPrincipalLabel(g.principal_kind,g.principal_id)})});
  const out=[...map.values()].map(p=>({...p,
    grants:PERM.grants.filter(g=>!g.revoked_at&&g.principal_kind===p.kind&&globMatch(g.principal_id||'*',p.id))}));
  // your own agent, acting as you: the old word patterns are its rules too
  out.unshift({kind:'user',id:'',label:'your agent',system:true,
    grants:[...PERM.grants.filter(g=>!g.revoked_at&&g.principal_kind==='user'),
            ...((cfg&&cfg.policies)||[]).map((p,i)=>({id:'legacy:'+i,action:'legacy policy',principal_kind:'user',principal_id:'',
              resource:p.match,effect:p.action==='deny'?'deny':'allow',source:'Rules tab',readonly:true}))]});
  return out;
}
/* how long a remembered yes lasts: one chat, until a time, or '' for until you take it back */
function permLasts(g){
  if(String(g.source_ref||'').startsWith('conv:'))return 'In one chat';
  if(!g.expires_at)return '';
  if(g.expires_at*1000<Date.now())return 'Ended';
  const t=new Date(g.expires_at*1000);
  return 'Until '+(t.toDateString()===new Date().toDateString()?t.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}):t.toLocaleDateString([],{day:'numeric',month:'short'}));
}
/* the ways in a rule can be limited to: anywhere else, the same step is refused and written down */
var PERM_SURFACES=['gui','tui','telegram','whatsapp','api','task','webhook'];
var PERM_SURF_WORDS={gui:'The desktop',tui:'The terminal',telegram:'Telegram',whatsapp:'WhatsApp',api:'Apps',task:'Schedules',webhook:'Webhooks'};

/* ---- what the buttons do: each one asks the server, and says so when it refuses ---- */
async function permSend(url,method,body,said){
  try{const r=await apiJSON(url,{method,headers:{'Content-Type':'application/json'},...(body?{body:JSON.stringify(body)}:{})});
    if(r.ok===false)throw new Error('That rule isn’t there any more.')}
  catch(e){toast(e.message||String(e),{kind:'err'});refreshApp('permissions');return false}
  if(said)toast(said,{kind:'ok'});
  refreshApp('permissions');return true;
}
function permKeep(gid){return permSend('/api/grants/'+encodeURIComponent(gid),'PUT',{keep:true},'✓ Kept until you take it back')}
function permToggle(gid,effect){return permSend('/api/grants/'+encodeURIComponent(gid),'PUT',{effect},effect==='deny'?'Refused from now on':'✓ Allowed from now on')}
function permSurfaces(gid,surfaces){return permSend('/api/grants/'+encodeURIComponent(gid),'PUT',{surfaces:surfaces||'*'},'✓ Saved')}
function permRevoke(gid){return permSend('/api/grants/'+encodeURIComponent(gid),'DELETE',null,'✓ Taken back. It asks again from now on.')}
async function permRescan(aid){
  try{await apiJSON('/api/apps/'+encodeURIComponent(aid)+'/manifest/propose',{method:'POST'})}
  catch(e){return toast(e.message||'The app could not be read.',{kind:'err'})}
  reviewManifest(aid);
}
/* let something that was stopped go: once and still watched, for good, or delete it. Every one is recorded */
async function permRelease(qid,mode){
  const q=(PERM.held||[]).find(x=>x.id===qid)||{};
  const name=q.label||q.principal_id||'it';
  const ask={once:['Let “'+name+'” run again?','It stays watched. If it does this again, it’s stopped again.'],
    forever:['Allow “'+name+'” for good?','It’s never stopped for going too fast again. Your decision is recorded.'],
    deleted:['Delete “'+name+'”?','This removes it for good.']}[mode];
  if(!await osConfirm(ask[0],ask[1],{danger:mode==='deleted',
      confirmText:{once:'Let it run',forever:'Allow for good',deleted:'Delete'}[mode]}))return;
  try{await apiJSON('/api/quarantine/'+encodeURIComponent(qid)+'/release',{method:'POST',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({mode})})}
  catch(e){return toast(e.message||String(e),{kind:'err'})}
  toast({once:'It runs again, and it’s still watched.',forever:'✓ Allowed for good',deleted:'Deleted'}[mode]);
  refreshApp('permissions');refreshApp('quarantine');refreshApp('apps');refreshApp('fabric');
}

async function reviewManifest(aid){
  let r; try{r=await (await fetch('/api/apps/'+aid+'/manifest')).json()}catch(e){return toast('failed to load manifest')}
  showConsent(r.manifest,[],async granted=>{
    await fetch('/api/apps/'+aid+'/manifest/approve',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({granted})});
    toast('✓ It may do what you ticked, and nothing else.'); refreshApp('permissions');
  });
}
/* consent modal: manifest permissions with required/optional toggles + prerequisite installs.
   missing = [{label, run:async fn}] */
/* what a permission lets the app do, in the Permissions app's own words (pmSay), as a sentence */
function consentSay(p){
  const t=typeof pmSay==='function'?String(pmSay({action:p.action||'*',resource:p.resource||'*',effect:'allow'})):(p.action||'*')+' '+(p.resource||'*');
  const x=t.replace(/<[^>]*>/g,'').replace(/^may /,'');return x.charAt(0).toUpperCase()+x.slice(1);
}
/* An app that is waiting for its permissions asks for them as it opens, once in this page.
   Before, an app somebody had just had made opened on "couldn't load, approve me in App Studio":
   the question was in another app, and nothing said to go there. */
var APP_ASKED=APP_ASKED||{};
async function appAsk(id){
  if(APP_ASKED[id])return;APP_ASKED[id]=1;
  let r;try{r=await apiJSON('/api/apps/'+encodeURIComponent(id)+'/manifest')}catch(e){return}
  if(r.status!=='proposed'||!r.manifest)return;
  const frames=()=>document.querySelectorAll('iframe[src^="/api/apps/'+id+'/"]');
  if(!((r.manifest.permissions||[]).length||r.manifest.database))return;
  showConsent(r.manifest,[],async granted=>{
    const x=await fetch('/api/apps/'+encodeURIComponent(id)+'/manifest/approve',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({granted})});
    if(!x.ok)return toast('That could not be saved. Try again from Permissions.',{kind:'err'});
    frames().forEach(f=>f.setAttribute('src',f.getAttribute('src')));      // it starts again, with what it may use
  });
}
function showConsent(manifest,missing,onApprove,trust){
  const perms=(manifest&&manifest.permissions)||[];
  /* Required items are deliberately locked — an app that cannot work without a
     capability must not offer to start without it. What was wrong was saying
     otherwise: the line promised "you can untick optional items" even when every
     row was required, and a disabled checkbox inside a cursor:pointer label still
     invites the click it will not answer. So the sentence follows the list, and a
     locked row stops pretending to be a control. */
  const optional=perms.filter(p=>!p.required).length;
  const howTo=!perms.length?''
    :optional?' You can untick what you don’t want, and take anything back later in Permissions.'
    :' It needs all of these to work. You can take them back later in Permissions.';
  const shield='<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" style="color:var(--acc,#5eead4)"><path d="M12 3l8 3v5c0 5-3.5 8.5-8 10-4.5-1.5-8-5-8-10V6l8-3z"/></svg>';
  const ov=document.createElement('div');
  ov.style.cssText='position:fixed;inset:0;z-index:9700;display:flex;align-items:center;justify-content:center;background:rgba(5,7,10,.55);backdrop-filter:blur(4px)';
  ov.innerHTML=`<div class="consent-box" role="dialog" aria-modal="true" aria-label="What this app may do">
    <div style="display:flex;align-items:center;gap:10px">${shield}<b style="font-size:15px">${esc(manifest.name||'This app')} asks for your permission</b></div>
    ${trust&&trust.registry?`<div class="consent-reg" style="margin:8px 0 0;padding:7px 10px;border-radius:8px;font-size:12.5px;border:1px solid ${
        trust.registry.revoked?'var(--warn,#f0b429)':'var(--ok,#34d399)'}">✓ From the Bento Registry: signed by <b>${esc(trust.registry.publisher||'?')}</b>, and the file matches that signature${
        trust.registry.revoked?' · the machine that signed it was revoked since':''}</div>`:''}
    ${trust?`<div style="margin:8px 0 0;padding:7px 10px;border-radius:8px;font-size:12.5px;border:1px solid ${
        trust.status==='verified'?'var(--ok,#34d399)':(trust.status==='bad-signature'||trust.status==='checksum-mismatch')?'var(--err)':'var(--line)'}">${
        trust.status==='verified'?'✓ Verified — '
        :(trust.status==='bad-signature'||trust.status==='checksum-mismatch')?'✗ Do not install — '
        :trust.registry&&trust.status==='unsigned'?'○ The package: ':'○ Unverified — '}${esc(trust.registry&&trust.status==='unsigned'
          ?'its checksum holds, and it carries no signature of its own besides the registry’s':(trust.note||''))}${
        trust.security&&trust.security!=='unscanned'?` · this machine's scan: ${esc(trust.security)}`:' · not security-scanned'}</div>${
      trust.drift?`<div style="margin:6px 0 0;padding:7px 10px;border-radius:8px;font-size:12.5px;border:1px solid var(--warn,#f0b429)">⚠ ${esc(trust.drift)}</div>`:''}${
      (trust.pin==='changed-key'||trust.pin==='changed-source')?`<div style="margin:6px 0 0;padding:7px 10px;border-radius:8px;font-size:12.5px;border:1px solid ${trust.pin==='changed-key'?'var(--err)':'var(--warn,#f0b429)'}">${trust.pin==='changed-key'?'✗':'⚠'} ${esc(trust.pinNote||'')}</div>`:''}`:''}
    ${trust&&trust.author?`<p class="mut" style="margin:6px 0 0;font-size:12px">${
        trust.author==='agent'?'🤖 written by an AI agent':trust.author==='hybrid'?'🤖✍ written by a person and an AI agent together':'✍ written by a person'}</p>`
      :trust&&trust.authorNote?`<p class="mut" style="margin:6px 0 0;font-size:12px">${esc(trust.authorNote)}</p>`:''}
    <p class="mut" style="margin:6px 0 12px">${esc((manifest.description||'').replace(/([^.!?])\s*$/,'$1.').replace(/^./,c=>c.toUpperCase()))}${howTo}</p>
    ${consentDbHTML(manifest.database)}
    ${perms.length?perms.map((p,i)=>`<label class="item" style="display:flex;gap:10px;align-items:flex-start;cursor:${p.required?'default':'pointer'}">
      <input type="checkbox" data-i="${i}" checked ${p.required?'disabled title="required — this app cannot run without it"':''}
        style="margin-top:3px;accent-color:var(--acc,#5eead4)${p.required?';opacity:.55':''}">
      <div class="grow" title="${esc((p.action||'*')+' · '+(p.resource||'*'))}"><div class="consent-say">${esc(consentSay(p))}</div>
        <div class="mut" style="font-size:12px">${esc(p.reason||'')}${p.required?' · needed for it to work':''}</div></div></label>`).join('')
      :'<p class="mut">It asks for nothing: this app only uses its own data.</p>'}
    ${(missing&&missing.length)?'<label style="display:block;margin-top:12px">Missing prerequisites</label>'+missing.map((m,j)=>`<div class="item"><div class="grow">${esc(m.label)}</div><button class="prq" data-j="${j}">Install</button></div>`).join(''):''}
    <div style="display:flex;gap:8px;justify-content:flex-end;margin-top:16px">
      <button class="c-cancel endbtn">Cancel</button><button class="c-ok save" style="margin:0">${
        optional?'Allow what’s ticked':'Allow'}</button></div>
  </div>`;
  document.body.appendChild(ov);
  ov.querySelectorAll('.prq').forEach(b=>{b.onclick=async()=>{
    b.textContent='installing…';b.disabled=true;
    try{await missing[+b.dataset.j].run();b.textContent='installed'}
    catch(e){b.textContent='failed';b.disabled=false}
  }});
  ov.querySelector('.c-cancel').onclick=()=>ov.remove();
  ov.querySelector('.c-ok').onclick=()=>{
    const granted=[...ov.querySelectorAll('input[type=checkbox]')].filter(c=>c.checked).map(c=>+c.dataset.i);
    ov.remove(); onApprove(granted);
  };
}
/* An app's own database (appdb.py), shown before it exists: every table and its columns. It is
   made when the person grants, in a file of its own that only this app can use. */
function consentDbHTML(db){
  const t=(db&&db.tables)||{},names=Object.keys(t);
  if(!names.length)return'';
  return `<details class="consent-db"><summary class="consent-db-h">What it keeps${pInfo('A separate file on this machine, apart from Bento\'s own data. Only this app can read or change it, and only the rows of these tables. It can\'t add tables by itself: a new one asks you again.')}</summary>`
    +names.map(n=>{const cols=Object.keys(t[n]||{}).map(c=>c.replace(/_/g,' ').replace(/ cents$/,''));
      return `<div class="consent-db-t"><b>${esc(n.replace(/_/g,' '))}</b><span title="${esc(cols.map((c,i)=>c+': '+Object.values(t[n])[i]).join(', '))}">${esc(cols.join(', '))}</span></div>`}).join('')+'</details>';
}
function reloadAppFrames(){ // a revoked capability shouldn't live on in an open iframe
  // the attribute as written, so the next lookup by "/api/apps/<id>/page" still finds it (05d-appver.js)
  document.querySelectorAll('iframe[src^="/api/apps/"]').forEach(f=>{f.setAttribute('src',f.getAttribute('src'))});
}
