/* ================= permissions app: the policy console ================= */
var PERM={tab:'flow',sel:null,q:'',showRevoked:false,grants:[],apps:[],opts:{principals:[],actions:[],resources:{}},att:null,_attPs:[],_mapPs:[],held:[],qhistory:[]};
function globMatch(pat,val){pat=(pat==null||pat==='')?'*':String(pat);
  return new RegExp('^'+pat.split('*').map(s=>s.replace(/[.+?^${}()|[\]\\]/g,'\\$&')).join('.*')+'$').test(val||'')}
async function renderPermissions(body,w){
  PERM.w=w||null;       // the Ledger tab ticks on the window, and sleeps with it
  try{PERM.grants=(await (await fetch('/api/grants'+(PERM.showRevoked?'?all=1':''))).json()).grants||[]}catch(e){PERM.grants=[]}
  try{PERM.opts=await (await fetch('/api/policy/options')).json()}catch(e){}
  try{PERM.apps=(await (await fetch('/api/apps')).json()).apps||[]}catch(e){PERM.apps=[]}
  try{PERM.appr=await (await fetch('/api/approvals')).json()}catch(e){PERM.appr={remembered:[],asked:[]}}
  try{const q=await (await fetch('/api/quarantine?history=1')).json();
      PERM.held=q.held||[];PERM.qhistory=(q.history||[]).filter(r=>r.released_at)}catch(e){PERM.held=[]}
  await loadConfig();
  const pending=PERM.apps.filter(a=>(a.manifest_status||'none')==='proposed').length;
  // Seven views and one action. The tabs are a segmented control (one row, scrolls on a
  // phone), the counts are badges, and adding a rule is a button, not a tab.
  const tabs=[['flow','Flow'],['map','Map'],['approvals','Approvals',(PERM.appr&&PERM.appr.remembered||[]).length,''],
    ['grants','Rules',PERM.grants.filter(g=>!g.revoked_at).length+((cfg&&cfg.policies)||[]).length,''],
    ['review','Apps',pending,'warn'],['quarantine','Quarantine',PERM.held.length,'err'],['ledger','Ledger'],['rules','Patterns']];
  body.innerHTML=`<div class="apptop perm-top">
    <span class="seg perm-seg" role="tablist">${tabs.map(([t,l,n,tone])=>`<button class="perm-tab${PERM.tab===t?' on':''}" data-t="${t}" role="tab" aria-selected="${PERM.tab===t}">${l}${n?`<i class="perm-n ${tone||''}">${n}</i>`:''}</button>`).join('')}</span>
    <input id="perm-q" class="perm-q" placeholder="Search apps, agents, rules…" value="${esc(PERM.q)}">
    <button class="endbtn perm-add${PERM.tab==='attach'?' on':''}" data-t="attach">＋ Add a rule</button>
  </div>
  <div id="perm-body" style="flex:1;overflow-y:auto;padding:12px 14px"></div>`;
  body.querySelectorAll('.perm-tab,.perm-add').forEach(b=>b.onclick=()=>{PERM.tab=b.dataset.t;renderPermissions(body)});
  $('#perm-q').oninput=e=>{PERM.q=e.target.value;permBody()};
  permBody();
}
function permBody(){
  const box=$('#perm-body');if(!box)return;
  // Rules (the old Policies app) and Ledger (the old Audit app) are tabs here now:
  // one place answers "what may it do, and what did it do" (APP_FOLD in 04-wm.js)
  ({flow:permFlow,map:permMap,approvals:permApprovals,grants:permGrantsView,review:permReview,quarantine:permQuarantine,
    rules:b=>renderPolicies(b),ledger:b=>renderAudit(b,PERM.w),
    attach:permAttachView}[PERM.tab]||permFlow)(box);
}
function permPrincipals(){
  const map=new Map();
  (PERM.opts.principals||[]).forEach(p=>map.set(p.kind+':'+p.id,{...p,label:p.label||p.id||p.kind}));
  PERM.grants.forEach(g=>{if(g.principal_kind==='user')return;
    const k=g.principal_kind+':'+(g.principal_id||'');
    if(!map.has(k))map.set(k,{kind:g.principal_kind,id:g.principal_id||'',label:permPrincipalLabel(g.principal_kind,g.principal_id)})});
  const out=[...map.values()].map(p=>({...p,
    grants:PERM.grants.filter(g=>!g.revoked_at&&g.principal_kind===p.kind&&globMatch(g.principal_id||'*',p.id))}));
  // the system principal: the main agent acting as you — legacy policies live here
  out.unshift({kind:'user',id:'',label:'System — main agent',system:true,
    grants:[...PERM.grants.filter(g=>!g.revoked_at&&g.principal_kind==='user'),
            ...((cfg&&cfg.policies)||[]).map((p,i)=>({id:'legacy:'+i,action:'legacy policy',
              resource:p.match,effect:p.action==='deny'?'deny':'allow',source:'Rules tab',readonly:true}))]});
  return out;
}
/* The policy map is 20c-permmap.js. */
/* How long a remembered grant lasts: one chat, until a time, or (no badge) until revoked. */
function permLasts(g){
  if(String(g.source_ref||'').startsWith('conv:'))return '<span class="badge" title="applies inside one conversation">one chat</span>';
  if(!g.expires_at)return '';
  const t=new Date(g.expires_at*1000);
  if(g.expires_at*1000<Date.now())return '<span class="badge err">expired</span>';
  return `<span class="badge" title="${esc(t.toLocaleString())}">until ${esc(t.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}))}</span>`;
}
/* Rules: every grant, grouped by who it is for, each a sentence (pmRuleRow, shared with
   the map). Filters are by effect and by where the rule came from, which is the
   question people actually ask ("what did that mission give itself?"). A group of
   team-matrix cells is folded, because they are most of the rows on a machine with a
   company and say one thing: who may ask whom. */
var PERM_SRC=[['all','Everything'],['user','You'],['definition','Missions'],['matrix','Team matrix'],['manifest','App manifests'],['remembered','Remembered']];
function permSrcKey(g){const ref=String(g.source_ref||'');
  if(ref.startsWith('conv:')||g.source==='remembered')return 'remembered';
  return ['user','definition','matrix','manifest'].includes(g.source||'user')?(g.source||'user'):'other'}
function permGrantsView(box){
  PERM.gf=PERM.gf||{eff:'all',src:'all'};
  const f=PERM.gf,q=PERM.q.toLowerCase();
  const ps=permPrincipals().map(p=>({...p,name:pmWhoLabel(p)}));
  // revoked rows are only in PERM.grants when "show removed" is on; permPrincipals drops them
  const dead=PERM.showRevoked?PERM.grants.filter(g=>g.revoked_at):[];
  const keep=g=>(f.eff==='all'||(f.eff==='deny')===(g.effect==='deny'))&&(f.src==='all'||permSrcKey(g)===f.src)
    &&(!q||(pmSay(g)+' '+g.action+' '+g.resource+' '+(g.note||'')+' '+pmSource(g)).toLowerCase().includes(q));
  const counts={};PERM_SRC.forEach(([k])=>counts[k]=0);
  ps.forEach(p=>p.grants.forEach(g=>{counts.all++;counts[permSrcKey(g)]=(counts[permSrcKey(g)]||0)+1}));
  const groups=ps.map(p=>{
    const mine=dead.filter(g=>g.principal_kind===p.kind&&(g.principal_id||'')===(p.id||''));
    const gs=[...p.grants,...mine].filter(g=>keep(g)||(q&&p.name.toLowerCase().includes(q)&&(f.eff==='all'||(f.eff==='deny')===(g.effect==='deny'))));
    return {p,gs}}).filter(x=>x.gs.length);
  const total=groups.reduce((n,x)=>n+x.gs.length,0);
  const openAll=!!q||groups.length<=4||f.src!=='all'||f.eff!=='all';
  const kind={user:'your agent',subagent:'specialist',flow:'mission',app:'app',team:'linked team'};
  box.innerHTML=`<div class="pr-bar">
      <span class="seg">${[['all','All'],['allow','Allows'],['deny','Refuses']].map(([k,l])=>`<button class="${f.eff===k?'on':''}" onclick="PERM.gf.eff='${jsq(k)}';permBody()">${l}</button>`).join('')}</span>
      <span class="pr-chips">${PERM_SRC.filter(([k])=>k==='all'||counts[k]).map(([k,l])=>`<button class="pr-chip${f.src===k?' on':''}" onclick="PERM.gf.src='${jsq(k)}';permBody()">${l} <i>${counts[k]}</i></button>`).join('')}</span>
      <label class="pr-rev"><input type="checkbox" id="perm-rev" ${PERM.showRevoked?'checked':''}> show removed</label>
    </div>
    <p class="mut pr-sum">${total} rule${total===1?'':'s'} for ${groups.length} ${groups.length===1?'agent or app':'agents and apps'}. Tap ✓ or ✕ to switch a rule; anything not listed asks first.</p>
    ${groups.map(({p,gs},i)=>{
      const live=gs.filter(g=>!g.revoked_at),d=live.filter(g=>g.effect==='deny').length;
      const cells=gs.filter(g=>g.source==='matrix'),rest=gs.filter(g=>g.source!=='matrix');
      const fold=cells.length>6&&f.src!=='matrix';
      return `<details class="pr-grp"${openAll||i<2?' open':''}>
        <summary><span class="pm-av" style="background:${tileBg(p.id||p.kind)}">${esc((p.name[0]||'?').toUpperCase())}</span>
          <b>${esc(p.name)}</b><span class="mut">${esc(kind[p.kind]||p.kind)}</span>
          <span class="pm-ct">${live.length-d?`<i class="ok">${live.length-d} allow</i>`:''}${d?`<i class="no">${d} refuse</i>`:''}</span></summary>
        <div class="pr-rows">${(fold?rest:gs).map(g=>pmRuleRow(g)).join('')}
          ${fold?`<details class="pr-cells"><summary>Team matrix: may ask ${cells.filter(g=>g.effect!=='deny').length} agent${cells.length===1?'':'s'}${cells.some(g=>g.effect==='deny')?`, may not ask ${cells.filter(g=>g.effect==='deny').length}`:''}</summary>${cells.map(g=>pmRuleRow(g)).join('')}</details>`:''}</div>
      </details>`}).join('')||emptyBox('Nothing matches','Try another filter, or clear the search.')}`;
  const cb=$('#perm-rev');if(cb)cb.onchange=e=>{PERM.showRevoked=e.target.checked;refreshApp('permissions')};
}
/* Approvals: every yes you asked it to remember (from an approval card, here or on a phone),
   how long each lasts, and the questions asked lately with how each ended. Asked for as "all
   these approvals should be listed somewhere to review and change". Change = keep it for good,
   switch it to refuse, or remove it (the same rows as Rules: one grant, two views). */
function permApprovals(box){
  const a=PERM.appr||{remembered:[],asked:[]},q=PERM.q.toLowerCase();
  const rem=(a.remembered||[]).filter(g=>!q||(pmSay(g)+' '+g.action+' '+g.resource+' '+(g.note||'')).toLowerCase().includes(q));
  const ask=(a.asked||[]).filter(r=>!q||(r.action+' '+r.resource+' '+r.reason+' '+r.who).toLowerCase().includes(q));
  const ans={allowed:['ok','allowed'],'not done':['no','not done'],waiting:['run','waiting']};
  box.innerHTML=`<p class="mut pr-sum">Every yes you asked Bento to remember, from a card here or on your phone. Switch one to refuse, keep it for good, or remove it.</p>
    <h3 class="pa-h">Remembered <i>${rem.length}</i></h3>
    ${rem.length?`<div class="pr-rows">${rem.map(g=>`<div class="pa-row">${pmRuleRow(g,permPrincipalLabel(g.principal_kind,g.principal_id))}${g.kept||g.expired?'':`<button class="endbtn pa-keep" onclick="permKeep('${jsq(g.id)}')" title="Keep this yes until you remove it">Keep for good</button>`}</div>`).join('')}</div>`
      :emptyBox('Nothing remembered yet','When an approval card offers Remember and you pick it, it is listed here.')}
    <h3 class="pa-h">Asked lately <i>${ask.length}</i></h3>
    ${ask.length?`<div class="pa-asked">${ask.map(r=>{const [tone,word]=ans[r.answer]||['',r.answer];
      return `<div class="pa-ask"><span class="pa-when">${esc(pmWhen(r.ts||0))}</span>
        <span class="pa-what"><b>${esc(permPrincipalLabel(r.principal_kind,r.principal_id))}</b> ${esc(pmSay({action:r.action,resource:r.resource,effect:'allow',principal_kind:r.principal_kind,principal_id:r.principal_id}))}
        ${r.reason?`<small>${esc(r.reason.slice(0,180))}</small>`:''}</span>
        <span class="badge ${tone==='ok'?'ok':tone==='no'?'err':'run'}">${esc(word)}</span>
        ${r.conversation_id?`<button class="endbtn" onclick="openApp('chat');setTimeout(()=>{try{openConv('${jsq(r.conversation_id)}')}catch(e){}},400)">Open the chat</button>`:''}</div>`}).join('')}</div>`
      :emptyBox('Nothing asked lately','')}`;
}
async function permKeep(gid){
  const r=await fetch('/api/grants/'+encodeURIComponent(gid),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({keep:true})});
  const j=await r.json().catch(()=>({}));
  if(!r.ok)return toast(j.error||'could not keep it',{kind:'err'});
  toast('✓ kept until you remove it');refreshApp('permissions');
}
/* Apps: what each app asked for. Waiting for you first (that is the only thing here that
   needs a decision), then approved, then the ones that never declared anything, folded. */
function permReview(box){
  const q=PERM.q.toLowerCase();
  const apps=PERM.apps.filter(a=>!q||(a.name||'').toLowerCase().includes(q)||(a.description||'').toLowerCase().includes(q));
  const live=a=>PERM.grants.filter(g=>!g.revoked_at&&g.principal_kind==='app'&&g.principal_id===a.id);
  const row=(a,kind)=>{
    const gs=live(a),full=gs.some(g=>g.action==='*'&&g.source==='legacy');
    return `<div class="pa-row">
      <span class="pm-av" style="background:${tileBg(a.id)}">${esc(((a.name||'?')[0]).toUpperCase())}</span>
      <div class="pa-txt"><span class="pa-name"><b>${esc(a.name)}</b>${full?'<span class="badge err">full access</span>':''}</span>
        <span class="mut">${a.description?esc(a.description):''}</span>
        <span class="pa-meta">${gs.length?gs.length+' rule'+(gs.length===1?'':'s')+' · '+esc(pmSay(gs[0]).replace(/^may /,'can '))+(gs.length>1?' and more':''):'no rules: asks first for everything'}</span></div>
      <span class="pa-acts">
        ${kind==='wait'?`<button class="endbtn pa-go" onclick="reviewManifest('${jsq(a.id)}')">Review</button>`:''}
        ${gs.length?`<button class="endbtn" onclick="PERM.sel='who:app:${jsq(a.id)}';PERM.tab='map';refreshApp('permissions')">Its rules</button>`:''}
        <button class="endbtn" title="${kind==='none'?'Read the app and draft the permissions it needs':'Read the app again and draft its permissions'}" onclick="permRescan('${jsq(a.id)}')">${kind==='none'?'Scan':'Rescan'}</button>
        <button class="pm-x" title="Export ${esc(a.name)}" aria-label="Export" onclick="window.open('/api/apps/${jsq(a.id)}/export')">⤓</button>
      </span></div>`};
  const wait=apps.filter(a=>(a.manifest_status||'none')==='proposed');
  const ok=apps.filter(a=>a.manifest_status==='approved');
  const none=apps.filter(a=>!['proposed','approved'].includes(a.manifest_status||'none'));
  box.innerHTML=`<p class="mut pr-sum">Each app says what it needs in a manifest. You approve it once, and it can then do exactly that and nothing more.</p>
    ${wait.length?`<div class="pa-sec warn"><div class="pm-sech">Waiting for you <span class="mut">${wait.length}</span></div>${wait.map(a=>row(a,'wait')).join('')}</div>`:''}
    ${ok.length?`<div class="pa-sec"><div class="pm-sech">Approved <span class="mut">${ok.length}</span></div>${ok.map(a=>row(a,'ok')).join('')}</div>`:''}
    ${none.length?`<details class="pa-sec"${q||(!wait.length&&!ok.length)?' open':''}><summary class="pm-sech">No manifest yet <span class="mut">${none.length}</span></summary>${none.map(a=>row(a,'none')).join('')}</details>`:''}
    ${apps.length?'':emptyBox('No apps','Apps you build or install show up here with what they asked for.')}`;
}
async function permRescan(aid){
  const r=await fetch('/api/apps/'+aid+'/manifest/propose',{method:'POST'});
  if(r.ok){toast('manifest drafted from the app source');reviewManifest(aid)}else toast('scan failed');
}
function permAttachView(box){
  const o=PERM.opts;
  PERM.att=PERM.att||{p:null,action:'tool.use',res:new Set(),effect:'allow',surf:new Set()};
  PERM.att.surf=PERM.att.surf||new Set();
  const att=PERM.att,q=PERM.q.toLowerCase();
  const ps=(o.principals||[]).filter(p=>!q||(p.label||'').toLowerCase().includes(q));
  PERM._attPs=ps;
  const resOpts=(o.resources&&o.resources[att.action])||[];
  box.innerHTML=`<p class="mut" style="margin-bottom:10px">Attach a policy by picking — nothing to type blind. Choose who, what capability, and which resources.</p>
  <div style="display:grid;grid-template-columns:250px 1fr 1.4fr;gap:14px;align-items:start">
    <div><div class="tmsec" style="margin:0 0 6px">1 · Who</div>
      <div style="max-height:360px;overflow-y:auto">${ps.map((p,i)=>`<div class="item" style="cursor:pointer;${att.p&&att.p.kind===p.kind&&att.p.id===p.id?'outline:1px solid var(--acc,#5eead4)':''}" onclick="permAttSel(${i})">
        <span style="width:22px;height:22px;border-radius:6px;background:${tileBg(p.id)};flex:0 0 22px;display:inline-flex;align-items:center;justify-content:center;font-size:10px;font-weight:700">${esc((p.label[0]||'?').toUpperCase())}</span>
        <div class="grow" style="min-width:0"><span style="font-size:12.5px">${esc(p.label)}</span><div class="mut" style="font-size:10px">${esc(p.kind)}</div></div></div>`).join('')||'<p class="mut">none yet</p>'}</div></div>
    <div><div class="tmsec" style="margin:0 0 6px">2 · Capability</div>
      ${(o.actions||[]).map(a=>`<button class="endbtn" style="margin:0 4px 4px 0;${att.action===a?'border-color:var(--acc,#5eead4);color:var(--acc,#5eead4)':''}" onclick="PERM.att.action='${jsq(a)}';PERM.att.res=new Set();permBody()">${a}</button>`).join('')}
      <div style="display:flex;gap:8px;margin-top:14px;align-items:center">
        <span class="mut" style="font-size:12px">Effect:</span>
        <button class="endbtn" onclick="PERM.att.effect=PERM.att.effect==='allow'?'deny':'allow';permBody()" style="color:${att.effect==='deny'?'var(--err,#f87171)':'var(--ok,#5eead4)'};border-color:${att.effect==='deny'?'var(--err,#f87171)':'var(--ok,#5eead4)'}">${att.effect==='deny'?'✕ deny':'✓ allow'}</button>
        <span class="mut" style="font-size:11px">${att.effect==='deny'?'blocks even things allowed elsewhere':'runs without asking'}</span>
      </div>
      <div style="margin-top:14px">
        <span class="mut" style="font-size:12px">IO gates <span style="font-size:10px">(none picked = every surface)</span>:</span><div style="margin-top:5px">
        ${PERM_SURFACES.map(s=>`<button class="endbtn" style="margin:0 4px 4px 0;${att.surf.has(s)?'border-color:var(--acc2,#22d3ee);color:var(--acc2,#22d3ee)':''}" onclick="PERM.att.surf.has('${jsq(s)}')?PERM.att.surf.delete('${jsq(s)}'):PERM.att.surf.add('${jsq(s)}');permBody()">${s}</button>`).join('')}</div>
        <span class="mut" style="font-size:11px">the rule only applies to calls arriving via these surfaces — elsewhere the IO is denied and logged</span>
      </div></div>
    <div><div class="tmsec" style="margin:0 0 6px">3 · Resources <span class="mut">(${att.res.size} picked)</span></div>
      <div style="max-height:300px;overflow-y:auto">${resOpts.map(r=>`<label class="item" style="cursor:pointer;display:flex;gap:8px;align-items:flex-start">
        <input type="checkbox" ${att.res.has(r.value)?'checked':''} onchange="permAttRes(this.dataset.v,this.checked)" data-v="${esc(r.value)}" style="margin-top:3px;accent-color:var(--acc,#5eead4)">
        <div class="grow" style="min-width:0"><div style="font-size:12.5px">${esc(r.label)}</div><div class="mut" style="font-family:var(--mono);font-size:10.5px;word-break:break-all">${esc(r.value)}</div></div></label>`).join('')||'<p class="mut">nothing available for this capability yet — connect servers / install skills first, or use a custom pattern below</p>'}</div>
      <input id="att-custom" placeholder="custom pattern (optional), e.g. tool:run_command git *" style="width:100%;margin-top:8px">
      <button class="save" style="margin-top:10px" onclick="permAttachGo()">Attach ${att.res.size?att.res.size+' rule'+(att.res.size===1?'':'s'):'rule'}${att.p?' to '+esc(att.p.label):''}</button>
    </div>
  </div>`;
}
function permAttSel(i){PERM.att.p=PERM._attPs[i];permBody()}
function permAttRes(v,on){if(on)PERM.att.res.add(v);else PERM.att.res.delete(v);permBody()}
async function permAttachGo(){
  const att=PERM.att;
  if(!att.p)return toast('pick who first (step 1)');
  const custom=($('#att-custom')?.value||'').trim();
  const resources=[...att.res];if(custom)resources.push(custom);
  if(!resources.length)return toast('pick at least one resource (step 3)');
  const surfaces=att.surf&&att.surf.size?[...att.surf].join(','):'*';
  for(const r of resources)
    await fetch('/api/grants',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({principal_kind:att.p.kind,principal_id:att.p.id,action:att.action,
        resource:r,effect:att.effect,surfaces,note:'attached from the policy console'})});
  toast(resources.length+' rule(s) attached to '+att.p.label+(surfaces!=='*'?' (gates: '+surfaces+')':''));
  PERM.att={p:att.p,action:att.action,res:new Set(),effect:att.effect,surf:new Set()};
  PERM.tab='map';PERM.sel='who:'+att.p.kind+':'+att.p.id;
  refreshApp('permissions');
}
async function permToggle(gid,effect){
  await fetch('/api/grants/'+gid,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({effect})});
  refreshApp('permissions');
}
/* IO gates: a grant can be scoped to the surfaces a call arrives on (import/export gates).
   Permitted on all three (GUI, TUI, channels)? it flows everywhere; scoped, it only flows
   there — anywhere else the call is denied and logged as an IO error. */
const PERM_SURFACES=['gui','tui','telegram','whatsapp','api','task','webhook'];
function permSurfBadge(g){
  const scoped=g.surfaces&&g.surfaces!=='*';
  return `<button class="endbtn" style="font-size:10px;${scoped?'color:var(--acc2,#22d3ee);border-color:var(--acc2,#22d3ee)':''}"
    title="IO gates — which ways in this rule applies on (desktop, terminal, Telegram, WhatsApp, API, tasks, webhooks). Click to change."
    onclick="permSurfaces('${jsq(g.id)}','${jsq(g.surfaces||'*')}')">⛩ ${scoped?esc(g.surfaces):'all'}</button>`;
}
async function permSurfaces(gid,cur){
  const v=await osPrompt('IO gates for this rule',{message:'Comma-separated from: '+PERM_SURFACES.join(', ')+' (* = every surface)',value:cur||'*'});
  if(v===null)return;
  const clean=v.trim()==='*'?'*':v.split(',').map(s=>s.trim()).filter(s=>PERM_SURFACES.includes(s)).join(',');
  if(v.trim()!=='*'&&!clean)return toast('no valid surfaces — use: '+PERM_SURFACES.join(', '));
  await fetch('/api/grants/'+gid,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({surfaces:clean||'*'})});
  toast('rule now applies on: '+(clean||'every surface'));
  refreshApp('permissions');
}
async function permRevoke(gid){
  await fetch('/api/grants/'+gid,{method:'DELETE'});
  toast('revoked'); refreshApp('permissions');
}
async function reviewManifest(aid){
  let r; try{r=await (await fetch('/api/apps/'+aid+'/manifest')).json()}catch(e){return toast('failed to load manifest')}
  showConsent(r.manifest,[],async granted=>{
    await fetch('/api/apps/'+aid+'/manifest/approve',{method:'POST',
      headers:{'Content-Type':'application/json'},body:JSON.stringify({granted})});
    toast('permissions granted — legacy access retired'); refreshApp('permissions');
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
    <p class="mut" style="margin:6px 0 12px">${esc((manifest.description||'').replace(/([^.!?])\s*$/,'$1.'))}${howTo}</p>
    ${consentDbHTML(manifest.database)}
    ${perms.length?perms.map((p,i)=>`<label class="item" style="display:flex;gap:10px;align-items:flex-start;cursor:${p.required?'default':'pointer'}">
      <input type="checkbox" data-i="${i}" checked ${p.required?'disabled title="required — this app cannot run without it"':''}
        style="margin-top:3px;accent-color:var(--acc,#5eead4)${p.required?';opacity:.55':''}">
      <div class="grow" title="${esc((p.action||'*')+' · '+(p.resource||'*'))}"><div class="consent-say">${esc(consentSay(p))}</div>
        <div class="mut" style="font-size:12px">${esc(p.reason||'')}${p.required?' · needed for it to work':' · you can untick it'}</div></div></label>`).join('')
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
  return `<div class="consent-db"><div class="consent-db-h">▦ Its own database${pInfo('A separate file on this machine, apart from Bento\'s own data. Only this app can read or change it, and only the rows of these tables. It can\'t add tables by itself: a new one asks you again.')}</div>`
    +names.map(n=>{const cols=Object.keys(t[n]||{}).map(c=>c.replace(/_/g,' ').replace(/ cents$/,''));
      return `<div class="consent-db-t"><b>${esc(n.replace(/_/g,' '))}</b><span title="${esc(cols.map((c,i)=>c+': '+Object.values(t[n])[i]).join(', '))}">${esc(cols.join(', '))}</span></div>`}).join('')+'</div>';
}
function reloadAppFrames(){ // a revoked capability shouldn't live on in an open iframe
  // the attribute as written, so the next lookup by "/api/apps/<id>/page" still finds it (05d-appver.js)
  document.querySelectorAll('iframe[src^="/api/apps/"]').forEach(f=>{f.setAttribute('src',f.getAttribute('src'))});
}


/* ================= quarantine: what the OS stopped, and why =================
   A held thing plus the evidence for holding it, so the answer to "why has my app
   stopped working" is on screen with numbers rather than in a log somebody has to
   go and find. Three ways out, and every one of them is recorded. */
function permQuarantine(box){
  const when=t=>new Date(t*1000).toLocaleString();
  const kindIcon={app:'▢',subagent:'◈',flow:'▲',permission:'⏸'};
  const held=(PERM.held||[]).map(q=>{
    const ev=q.evidence||{};
    // one permission held on its own (policy._perm_hold): the rest of its block keeps working
    if(q.principal_kind==='permission')return `<div class="provbox" style="border-color:var(--warn,#d97706)">
      <div class="ptitle" style="margin-top:0;flex-wrap:wrap">⏸ ${esc(q.label||q.principal_id)}
        <span class="sub">one permission · held ${when(q.created_at)}</span></div>
      <div class="sub" style="margin:2px 0 6px">It was ${esc(q.reason||'asked for again and again')}. Only this
        permission is held: everything else keeps working, and nothing asks you about it until you decide.</div>
      <div class="row" style="margin-top:8px;gap:6px;flex-wrap:wrap">
        <button class="pact" onclick="permRelease('${jsq(q.id)}','once')" title="it may ask you again, and is held again if it keeps asking">Let it ask again</button>
        <button class="endbtn" onclick="permRelease('${jsq(q.id)}','forever')" title="never hold this permission for being asked often; recorded as your decision">Never hold it</button>
      </div></div>`;
    return `<div class="provbox" style="border-color:var(--err,#f87171)">
      <div class="ptitle" style="margin-top:0">${kindIcon[q.principal_kind]||'•'}
        ${esc(q.label||q.principal_id)}
        <span class="sub">· ${esc(q.principal_kind)} · held ${when(q.created_at)}</span></div>
      <div class="sub" style="margin:2px 0 6px">${esc(q.reason||'')}</div>
      ${ev.count?`<div class="sub">it made <b>${ev.count}</b> ${ev.class==='llm'?'model':'tool'}
        call${ev.count===1?'':'s'} in ${Math.round(ev.window)}s — the limit is ${ev.allowed}${
        ev.tool?', calling <code>'+esc(String(ev.tool).split('→').pop())+'</code>':''}</div>`:''}
      <div class="sub" style="margin-top:6px">Nothing it asks for runs while it is held.</div>
      <div class="row" style="margin-top:8px;gap:6px;flex-wrap:wrap">
        <button onclick="permRelease('${jsq(q.id)}','once')"
          title="let it run again — it can be held again if it does this once more">Let it run once</button>
        <button onclick="permRelease('${jsq(q.id)}','forever')"
          title="never hold this again for going too fast — recorded as your decision">Allow forever</button>
        <button style="color:var(--err,#f87171)" onclick="permRelease('${jsq(q.id)}','deleted')"
          title="delete it">Delete it</button>
      </div></div>`;
  }).join('')||`<p class="mut">Nothing is quarantined. If an app, agent or flow starts calling
    in a loop — too many model calls or too many tool calls in a short window — the OS stops it
    here and tells you why, rather than letting it run all night.</p>`;
  const past=(PERM.qhistory||[]).map(q=>{
    const said={once:'let it run once',forever:'allowed forever',deleted:'deleted'}[q.release_mode]
      ||esc(q.release_mode||'released');
    return `<div class="sub">${when(q.created_at)} · <b>${esc(q.label||q.principal_id)}</b>
      (${esc(q.principal_kind)}) — ${esc(q.reason||'')} → <b>${said}</b> by ${esc(q.released_by||'user')}</div>`;
  }).join('');
  box.innerHTML=`<div class="ptitle" style="margin-top:0">Held now</div>${held}
    ${past?`<div class="ptitle" style="margin-top:14px">Earlier decisions</div>
      <div class="sub" style="margin-bottom:6px">Kept on the record — "allow forever" is an
      exemption somebody made, and it should stay visible.</div>${past}`:''}`;
}
/* Quarantine as an app in its own right.

   It was only ever a tab inside the policy console, which is the wrong place to keep
   it: Permissions is where you go to think about rules, and quarantine is where you
   go when something has ALREADY stopped working and you want to know why. Nobody
   whose app just went quiet thinks "I should check the policy console" — so the
   answer has to be somewhere you can find without knowing the architecture.

   Same renderer, two homes. `permQuarantine` still draws the tab; this only loads the
   data the tab gets for free from `renderPermissions` and hands it the same box. A
   second copy of the list would drift, and the drift would be in the screen that
   explains why the OS stopped something. */
async function permRelease(qid,mode){
  const q=(PERM.held||[]).find(x=>x.id===qid)||{};
  const name=q.label||q.principal_id||'it';
  const ask={once:['Let “'+name+'” run again?','It stays watched — if it does this again it is held again.'],
    forever:['Allow “'+name+'” forever?','It will never be held for going too fast again. Your decision is recorded.'],
    deleted:['Delete “'+name+'”?','This removes it for good.']}[mode];
  if(!await osConfirm(ask[0],ask[1],{danger:mode==='deleted',
      confirmText:{once:'Let it run',forever:'Allow forever',deleted:'Delete'}[mode]}))return;
  const r=await fetch('/api/quarantine/'+qid+'/release',{method:'POST',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({mode})}).then(r=>r.json());
  if(r.error)return toast(r.error);
  toast({once:'released — still watched',forever:'allowed forever',deleted:'deleted'}[mode]);
  refreshApp('permissions');refreshApp('quarantine');refreshApp('apps');refreshApp('fabric');
}
