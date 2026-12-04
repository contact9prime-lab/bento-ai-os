/* ================= audit — the access ledger =================
   Logs answer "what happened". This answers "who was allowed to do what, arriving
   on which way in, and under which rule" — the question you cannot grep a JSON
   blob for. Every PDP decision writes one row, in the same vocabulary grants are
   written in, so a filter here and a grant in the Permissions app describe the
   same thing.

   `var`, not `let` — see the note at the top of 25a-gallery.js. */
var audFilter={effect:'',action:'',principal_kind:'',surface:'',q:'',since:24,here:false};

/* The ledger is hash-chained (memory.audit_verify); this asks the server to walk it.
   Admin-only on a machine with accounts, and the refusal says so. */
async function audVerify(btn){
  if(btn)btn.disabled=true;
  try{
    const v=await apiJSON('/api/audit/verify');
    if(v.ok)toast('✓ the ledger is intact: '+(v.checked||0)+' rows, each chained to the last');
    else ledgerFixOpen('');   // what changed, and the way back when there is one (19b-ledgerfix.js)
  }catch(e){toast('could not check the ledger: '+(e.message||e))}
  finally{if(btn)btn.disabled=false}
}
async function renderAudit(body,w){
  const qs=new URLSearchParams();
  Object.entries(audFilter).forEach(([k,v])=>{
    if(!v)return;
    if(k==='since')qs.set('since',String(Math.floor(Date.now()/1000-v*3600)));
    else qs.set(k,v);
  });
  // The ledger is the whole record, so it shows every space unless you narrow it to the
  // one you are in; the counts above and the list below always use the same filter
  // (they did not, and "2 denied" sat over "Nothing in this period").
  qs.delete('here');
  const sp=audFilter.here&&typeof activeSpace==='function'?activeSpace():'';
  if(sp)qs.set('space',sp);
  const since=audFilter.since?Math.floor(Date.now()/1000-audFilter.since*3600):0;
  const [d,sum]=await Promise.all([
    fetch('/api/audit?limit=400&'+qs).then(r=>r.json()).catch(()=>({entries:[]})),
    fetch('/api/audit/summary?since='+since+(sp?'&space='+encodeURIComponent(sp):'')).then(r=>r.json()).catch(()=>({effects:{}}))]);
  const e=sum.effects||{};
  const RANGE=[[1,'1h'],[24,'24h'],[168,'7d'],[720,'30d'],[0,'All']];
  const pb=panelShell(body,{
    title:'Ledger',
    sub:'every capability decision, as it was decided',
    search:{id:'aud-q',placeholder:'Search resource, reason or detail…'},
    actions:`<span class="seg">${RANGE.map(([h,l])=>
        `<button class="${audFilter.since===h?'on':''}" onclick="audRange(${h})">${l}</button>`).join('')}</span>
      <select onchange="audSet('effect',this.value)" style="flex:0 0 auto">
        <option value="">every outcome</option>
        <option value="allow" ${audFilter.effect==='allow'?'selected':''}>allowed</option>
        <option value="deny" ${audFilter.effect==='deny'?'selected':''}>denied</option>
        <option value="ask" ${audFilter.effect==='ask'?'selected':''}>asked</option>
      </select>
      <select onchange="audSet('principal_kind',this.value)" style="flex:0 0 auto">
        <option value="">anyone</option>
        ${['user','app','subagent','flow','team','peer','council','system'].map(k=>
          `<option value="${k}" ${audFilter.principal_kind===k?'selected':''}>${k}</option>`).join('')}
      </select>
      <select onchange="audSet('surface',this.value)" style="flex:0 0 auto">
        <option value="">any way in</option>
        ${['gui','tui','telegram','whatsapp','api','task','webhook','team'].map(k=>
          `<option value="${k}" ${audFilter.surface===k?'selected':''}>${k}</option>`).join('')}
      </select>
      ${typeof activeSpace==='function'&&activeSpace()?`<span class="seg" title="Which space's decisions to show"><button class="${audFilter.here?'':'on'}" onclick="audSet('here',false)">Every space</button><button class="${audFilter.here?'on':''}" onclick="audSet('here',true)">This space</button></span>`:''}
      <button class="endbtn" onclick="audVerify(this)" title="Every row is chained to the one before it, so an edited or deleted row shows up here">Check the chain</button>`,
  });
  const q=$('#aud-q');
  if(q){q.value=audFilter.q;q.oninput=audSearch}
  const stat=(n,l,cls)=>`<div class="stat" style="text-align:center"><div class="val ${cls||''}">${n||0}</div><div class="lbl">${l}</div></div>`;
  // "denied" or "asked" means decisions: a rule written as a deny is a change, not a refusal
  if(audFilter.effect)d.entries=(d.entries||[]).filter(a=>!String(a.action||'').startsWith('grant.'));
  AUD_ROWS=d.entries||[];
  AUD_NAMES=d.names||{};
  const rows=(d.entries||[]).map(a=>{
    // a permission change records the rule it wrote; it is not a decision allowed or refused
    const change=String(a.action||'').startsWith('grant.');
    const cls=change?'':a.effect==='deny'?'audden':a.effect==='ask'?'audask':'audok';
    const who=audWho(a);
    const out=a.outcome&&a.outcome!=='ok'?`<span class="badge">${esc(a.outcome)}</span>`:'';
    const t=new Date(a.ts*1000),today=new Date().toDateString()===t.toDateString();
    const yest=new Date(Date.now()-864e5).toDateString()===t.toDateString();
    const day=today?'today':yest?'yesterday':t.toLocaleDateString([],{day:'numeric',month:'short'});
    const where=!audFilter.here&&a.space_id&&typeof spaceName==='function'?`<span class="badge" title="the space it happened in">${esc(spaceName(a.space_id))}</span>`:'';
    return `<div class="item aud-row">
      <div class="aud-when" title="${esc(t.toLocaleString())}"><b>${esc(t.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}))}</b><span>${esc(day)}</span></div>
      <span class="audpill ${cls}"${change?` title="a ${esc(a.effect||'')} rule was ${a.action==='grant.revoke'?'removed':'written'}"`:''}>${change?'changed':esc(a.effect||'?')}</span>
      <div class="grow"><div class="aud-say" title="${esc((a.action||'')+' '+(a.resource||''))}"><b>${esc(who)}</b> ${esc(audSay(a))} ${out} ${where}</div>
        <div class="sub">${a.surface?'via '+esc(audVia(a.surface))+' · ':''}${a.stage
          ?`<a href="#" class="aud-at" onclick="audPath(event,'${jsq(a.id)}')" title="see the path it took through the gate">decided at ${esc(audStage(a.stage))}</a>`
          :change?'a permission change':'rule '+esc(a.rule||'default')}${a.duration_ms?' · '+esc(audTook(a)):''}
          <span class="aud-raw">${esc(a.action||'')} ${esc(a.resource||'')}</span></div>
          ${a.reason||a.detail?`<div class="aud-why" onclick="this.classList.toggle('open')" title="show it all">${esc(a.reason||'')}${a.reason&&a.detail?' — ':''}${esc((a.detail||'').slice(0,600))}</div>`:''}</div></div>`;
  }).join('');
  const denied=(sum.top_denied||[]).slice(0,5);
  pb.innerHTML=`
    <div class="tmgrid" style="margin-bottom:10px">
      ${stat(sum.total,'decisions')}${stat(e.allow,'allowed','audok')}
      ${stat(e.deny,'denied','audden')}${stat(e.ask,'asked','audask')}
    </div>
    ${denied.length?`<div class="ptitle">Most refused</div>`+denied.map(t=>
      `<div class="item"><div class="grow" title="${esc(t.action+' '+t.resource)}">${esc(audBase(t)||audNamed(t.action+' '+t.resource))}</div>
       <span class="badge">${t.n}×</span></div>`).join(''):''}
    <div class="ptitle" style="margin-top:12px">Decisions</div>
    ${rows||emptyBox('Nothing in this period','Every tool call, MCP call, file write and model choice is recorded here as it is decided.')}`;
  if(w)winTick(w,()=>refreshApp('audit'),10000,{key:'audit',now:false});
}
function audSet(k,v){audFilter[k]=v;refreshApp('audit')}
function audRange(h){audFilter.since=h;refreshApp('audit')}
var _audT=null;
function audSearch(ev){clearTimeout(_audT);const v=ev.target.value;
  _audT=setTimeout(()=>{audFilter.q=v;refreshApp('audit')},220)}
/* "decided at <step>": the Flow tab, with this row's path lit (20b-permflow.js). */
var AUD_ROWS=[];
function audStage(k){const s=((typeof PF!=='undefined'&&PF.stages)||[]).find(x=>x.key===k);
  return s?s.label:({hard:'hard blocks',builtin:'built-in protection',reach:'hands',folders:'company folders',channel:'channel',
    taint:'outside content',rate:'speed limit',team:'team matrix',rules:'your rules',
    default:'default',person:'always a person'}[k]||k)}
function audPath(ev,id){
  if(ev)ev.preventDefault();
  const a=AUD_ROWS.find(x=>x.id===id);if(!a)return;
  PF.trace=null;PF.pick=a;PF.recent=[a,...PF.recent.filter(x=>x.id!==a.id)].slice(0,12);
  PERM.tab='flow';openApp('permissions');refreshApp('permissions');
}

/* A ledger row in words (reported as "I don't know what @ means here"): who did it, by name, and what it
   did to what, in a sentence. `memory:user@<id>` is an account's own memory; the id is turned into the
   account's name from /api/audit's `names`. The raw action and resource stay on hover and in small grey
   type, so the words never hide what was recorded. */
var AUD_NAMES=AUD_NAMES||{};
function audName(id){const n=AUD_NAMES[id];return n?(n.me?'you':n.name):''}
function audWho(a){
  const k=a.principal_kind||'',id=a.principal_id||'';
  if(k==='user'){const n=audName(id);return n?(n==='you'?'You':n):(id&&id!=='owner'?id:(typeof agentName==='function'?agentName():'Your agent'))}
  if(k==='system')return ({definition:'A mission’s setup','backup-schedule':'The backup schedule',owner:'Bento'})[id]||(id?id.replace(/-/g,' '):'Bento itself');
  const kind={subagent:'specialist',flow:'mission',app:'app',team:'linked team',peer:'peer',pool:'community machine',council:'council'}[k]||k;
  return id?`${id.replace(/^subagent\//,'')} (${kind})`:kind;
}
function audWhose(r){
  const m=String(r||'').match(/^(memory|kg):user[@:]([0-9a-f]+)$/);
  if(!m)return '';
  const n=audName(m[2]);
  return n==='you'?'your own':n?n+'’s':'an account’s';
}
/* What was decided, in its plain form ("save to your memory"), then said by how it ended: done for an
   allow, "wanted to" for an ask, "tried to" for a refusal. A sentence in the past tense must never claim
   something happened that the gate held back. */
function audBase(a){
  const act=a.action||'',r=String(a.resource||'');
  const whose=audWhose(r);
  if(act==='memory.write')return whose?`save to ${whose} memory`:r==='memory:community'?'share a note with the community':r==='memory:auto'?'keep something it learned':'save to memory';
  if(act==='memory.read')return whose?`read ${whose} memory`:r==='memory:community'?'read the community notes':'read memory';
  if(act==='kg.write')return whose?`add to ${whose} knowledge graph`:'add to the knowledge graph';
  if(act==='kg.read')return whose?`read ${whose} knowledge graph`:'read the knowledge graph';
  if(act.startsWith('backup.'))return {'backup.create':'make a backup','backup.prune':'remove old backups','backup.schedule':'change the backup schedule'}[act]||'';
  if(act==='ledger.repair')return 'repair the ledger';
  if(act.startsWith('seal.'))return {'seal.create':'seal '+(audWhose('memory:'+r.replace(/^user:/,'user@'))||'an account’s')+' secrets','seal.away':'change which secrets work while nobody is signed in'}[act]||'';
  if(typeof pmSay==='function'){const w=pmSay({action:act,resource:r,effect:'allow'}).replace(/^may /,'');
    if(w&&w!==act+' '+r)return w}
  return '';
}
var AUD_PAST={use:'used',run:'ran',read:'read',write:'wrote',fetch:'fetched',start:'started',hand:'handed',ask:'asked',
  send:'sent',get:'got',do:'did',save:'saved',share:'shared',keep:'kept',add:'added',make:'made',remove:'removed',seal:'sealed',
  change:'changed',repair:'repaired'};
function audSay(a){
  const act=a.action||'',r=String(a.resource||'');
  if(act.startsWith('grant.')){
    // recorded as "<kind>:<id> <action> <resource>": the rule's own words, as Permissions says them
    const [p0,ga,...gr]=r.split(' '),[pk,...pid]=String(p0||'').split(':');
    const who=audWho({principal_kind:pk,principal_id:pid.join(':')});
    const rule=typeof pmSay==='function'?pmSay({action:ga||'',resource:gr.join(' '),effect:a.effect}):(ga+' '+gr.join(' '));
    return (act==='grant.revoke'?'removed the rule “':'wrote the rule “')+who+' '+rule+'”';
  }
  const base=audBase(a);
  if(!base)return audNamed(act.replace(/[._]/g,' ')+(r?' · '+r:''));
  if(a.effect==='ask')return 'wanted to '+base;
  if(a.effect==='deny')return 'tried to '+base;
  return base.replace(/^(\w+)/,m=>AUD_PAST[m]||m);
}
/* Any account id left in a fallback line ("user:3e60…", "user@3e60…") becomes the account's name. */
function audNamed(t){return String(t||'').replace(/user[@:]([0-9a-f]{6,32})\b/g,(m,id)=>{const n=audName(id);return n==='you'?'your account':n||'an account'})}
function audVia(s){return {gui:'the desktop',desktop:'the desktop',tui:'the terminal',telegram:'Telegram',whatsapp:'WhatsApp',api:'an app',task:'a schedule',webhook:'a webhook',team:'a linked team'}[s]||s||'somewhere unknown'}
function audTook(a){
  const ms=+a.duration_ms||0,t=ms<1000?ms+' ms':ms<60000?(ms/1000).toFixed(ms<10000?1:0)+' s':Math.round(ms/60000)+' min';
  return (a.effect==='ask'?'waited ':'took ')+t;
}
