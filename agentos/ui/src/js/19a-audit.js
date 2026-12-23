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
        ${['user','app','subagent','flow','team','peer','client','council','system'].map(k=>
          `<option value="${k}" ${audFilter.principal_kind===k?'selected':''}>${k}</option>`).join('')}
      </select>
      <select onchange="audSet('surface',this.value)" style="flex:0 0 auto">
        <option value="">any way in</option>
        ${[['gui','the desktop'],['tui','the terminal app'],['telegram','Telegram'],['whatsapp','WhatsApp'],['api','an app'],['task','a schedule'],['webhook','a webhook'],['team','a linked team'],['netwatch','the connection watcher']].map(([k,w])=>
          `<option value="${k}" ${audFilter.surface===k?'selected':''}>${w}</option>`).join('')}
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
  const rows=(d.entries||[]).map(a=>{
    // a permission change records the rule it wrote; it is not a decision allowed or refused
    const change=String(a.action||'').startsWith('grant.');
    const cls=change?'':a.effect==='deny'?'audden':a.effect==='ask'?'audask':'audok';
    // the row in words (ledgerwords.py): names for ids, where it came from, the chat that asked
    const sd=a.said||{};
    const who=sd.who||(a.principal_id?`${a.principal_kind}:${a.principal_id}`:a.principal_kind);
    const chat=sd.chat?`<div class="aud-chat">In <a href="#" onclick="audChat(event,'${jsq(sd.chat.id)}')">${esc(sd.chat.title)}</a>${sd.chat.asked?`: <q>${esc(sd.chat.asked)}</q>`:''}</div>`:'';
    const out=a.outcome&&a.outcome!=='ok'?`<span class="badge">${esc(a.outcome)}</span>`:'';
    const t=new Date(a.ts*1000),today=new Date().toDateString()===t.toDateString();
    const yest=new Date(Date.now()-864e5).toDateString()===t.toDateString();
    const day=today?'today':yest?'yesterday':t.toLocaleDateString([],{day:'numeric',month:'short'});
    const where=!audFilter.here&&a.space_id&&typeof spaceName==='function'?`<span class="badge" title="the space it happened in">${esc(spaceName(a.space_id))}</span>`:'';
    return `<div class="item aud-row">
      <div class="aud-when" title="${esc(t.toLocaleString())}"><b>${esc(t.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}))}</b><span>${esc(day)}</span></div>
      <span class="audpill ${cls}"${change?` title="a ${esc(a.effect||'')} rule was ${a.action==='grant.revoke'?'removed':'written'}"`:''}>${change?'changed':esc(a.effect||'?')}</span>
      <div class="grow"><code>${esc(a.action||'')}</code> <span title="${esc(a.resource||'')}">${esc(sd.resource||a.resource||'')}</span> ${out} ${where}${a.machine?'<span class="badge" title="A program the machine started, not an account">the machine</span>':''}
        ${chat}<div class="sub">${esc(who)} · from ${esc(sd.where||a.surface||'Bento itself')}${sd.for?' · '+esc(sd.for):''} · ${a.stage
          ?`<a href="#" class="aud-at" onclick="audPath(event,'${jsq(a.id)}')" title="see the path it took through the gate">decided at ${esc(audStage(a.stage))}</a>`
          :'rule '+esc(a.rule||'default')}
          ${a.duration_ms?' · '+a.duration_ms+'ms':''}
          ${(sd.reason||a.reason)?'<br>'+esc(sd.reason||a.reason):''}${a.detail&&!(change&&sd.who)?'<br>'+esc(a.detail.slice(0,200)):''}</div></div></div>`;
  }).join('');
  const denied=(sum.top_denied||[]).slice(0,5);
  pb.innerHTML=`
    <div class="tmgrid" style="margin-bottom:10px">
      ${stat(sum.total,'decisions')}${stat(e.allow,'allowed','audok')}
      ${stat(e.deny,'denied','audden')}${stat(e.ask,'asked','audask')}
    </div>
    ${denied.length?`<div class="ptitle">Most refused</div>`+denied.map(t=>
      `<div class="item"><div class="grow"><code>${esc(t.action)}</code> ${esc(t.resource)}</div>
       <span class="badge">${t.n}×</span></div>`).join(''):''}
    <div class="ptitle" style="margin-top:12px">Decisions</div>
    ${rows||emptyBox('Nothing in this period','Every tool call, MCP call, file write and model choice is recorded here as it is decided.')}`;
  if(w)winTick(w,()=>refreshApp('audit'),10000,{key:'audit',now:false});
}
function audSet(k,v){audFilter[k]=v;refreshApp('audit')}
function audChat(e,cid){e.preventDefault();openApp('chat');setTimeout(()=>{if(typeof openConv==='function')openConv(cid)},200)}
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
