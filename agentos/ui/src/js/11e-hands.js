/* ================= brains, hands and agents (Settings) =================
   Executors → the hands editor (agentos/hands.py over /api/hands).
   Agents    → the lead agent's hands, every other agent's card, and the map
               (agentos/agentmap.py over /api/agents and /api/agents/graph).
   One computation on the server feeds all of it, so the card, the map and
   `bento agents` cannot disagree about who reaches what.
   Faces — TUI: `bento hands`, `bento agents [map|hands]`. SUI: this page, nothing
   native. Phone: every control keeps the --tap floor; the map scrolls sideways
   rather than squeezing four columns into 390px. */
var HANDS={data:null,edit:null};
var AGENTS={data:null,focus:''};

/* `sub` names a section of the tab (SETSUBS in 11l-setsubs.js), so a link can land on the
   card it is about rather than at the top of a long tab. */
function settingsGo(tab,sub){
  tab=(typeof SETTAB_ALIAS!=='undefined'&&SETTAB_ALIAS[tab])||tab;
  SETTAB=tab;try{localStorage.setItem('settab',tab)}catch(e){}
  if(sub&&typeof setSubSet==='function')setSubSet(tab,sub);
  const b=document.querySelector(`.prefs-side button[data-t="${tab}"]`);
  if(b)b.click();
  if(sub&&typeof setSubShow==='function')setSubShow(sub,true);
}

/* ---------------- Executors: the hands editor ---------------- */
async function renderHands(){
  const box=document.getElementById('hands-list');if(!box)return;
  // apiJSON, never a bare .json(): a server older than the page answers 404 with JSON, and
  // reading that as the list threw later and left "loading…" on screen for good
  try{HANDS.data=await apiJSON('/api/hands')}catch(e){box.innerHTML='<p class="mut">could not load executors: '+esc(e.message)+'</p>';return}
  const d=HANDS.data;
  box.innerHTML=`<div class="hands-top"><button class="pact" onclick="handsEdit('')">＋ New executor</button></div>`
    +d.profiles.map(p=>`<div class="hands-card" data-name="${esc(p.name)}">
      <div class="hands-h"><b>${esc(p.name)}</b>${p.builtin?'<span class="brainchip">built in</span>':''}
        <span class="sp"></span>
        <button class="endbtn" onclick="handsEdit('${jsq(p.name)}')">Edit</button>
        <button class="endbtn" onclick="handsEdit('${jsq(p.name)}',true)">Duplicate</button>
        ${p.builtin?'':`<button class="endbtn" onclick="handsDelete('${jsq(p.name)}')">Delete</button>`}</div>
      <div class="hands-sum">${esc(p.summary)}</div>
      ${p.description?`<div class="mut hands-desc">${esc(p.description)}</div>`:''}
      <div class="mut hands-used">${(p.used_by||[]).length?'Used by '+p.used_by.map(n=>esc(n)).join(', '):'No agent uses it yet'}</div>
      ${HANDS.edit&&HANDS.edit.from===p.name?'<div class="hands-ed" id="hands-ed"></div>':''}
    </div>`).join('')
    +(HANDS.edit&&HANDS.edit.from===''?'<div class="hands-card"><div class="hands-ed" id="hands-ed"></div></div>':'');
  if(HANDS.edit)handsPaintEditor();
}
function handsEdit(name,dup){
  const d=HANDS.data||{profiles:[]};
  const p=d.profiles.find(x=>x.name===name);
  const base=p?JSON.parse(JSON.stringify(p.spec)):{tools:[],folders:[{path:'@workspace',mode:'ro'}],web:'none',mcp:[]};
  HANDS.edit={from:dup?'':(name||''),name:dup?(name+'-copy'):(name||''),exists:!!p&&!dup,
    description:p&&!dup?(p.description||''):'',spec:base};
  renderHands();
}
function handsPaintEditor(){
  const el=document.getElementById('hands-ed');if(!el||!HANDS.edit)return;
  const e=HANDS.edit,s=e.spec,d=HANDS.data;
  const every=s.tools.includes('*');
  const shell=every||(d.shell_tools||[]).some(t=>s.tools.includes(t));
  const groups=Object.entries(d.tools||{}).map(([g,ns])=>{
    const n=ns.filter(t=>s.tools.includes(t)).length;
    return `<details class="hands-grp"><summary>${esc(g)} <span class="mut">${n}/${ns.length}</span></summary>
      <div class="hands-tools">${ns.map(t=>`<label class="tlk-chk"><input type="checkbox" data-tool="${esc(t)}" ${s.tools.includes(t)?'checked':''}><span>${esc(t)}</span></label>`).join('')}</div></details>`}).join('');
  const webMode=Array.isArray(s.web)?'list':s.web;
  const mcpMode=s.mcp.includes('*')?'all':(s.mcp.length?'some':'none');
  el.innerHTML=`<div class="hands-form">
    <label>Name<input id="he-name" value="${esc(e.name)}" ${e.exists?'disabled':''} autocomplete="off" autocapitalize="off" spellcheck="false"></label>
    <label>What it is for<input id="he-desc" value="${esc(e.description)}" placeholder="e.g. writes reports into the shared folder"></label>
    <div class="hands-sec"><b>Tools</b>
      <label class="tlk-chk"><input type="radio" name="he-tm" value="all" ${every?'checked':''}><span>Every tool</span></label>
      <label class="tlk-chk"><input type="radio" name="he-tm" value="some" ${every?'':'checked'}><span>Only the ones ticked</span></label>
      ${every?'':`<div class="hands-groups">${groups}</div>`}
      ${shell?`<p class="mut tlk-why">Includes a shell, which can reach any folder the machine allows, beyond the list below. ${pInfo('Leave the shell tools out if you want the folder list to be a real limit.')}</p>`:''}</div>
    <div class="hands-sec"><b>Folders</b>
      <div id="he-folders">${s.folders.map((f,i)=>`<div class="hands-folder"><input data-fi="${i}" value="${esc(f.path)}" placeholder="~/projects or /srv/data" autocomplete="off" autocapitalize="off" spellcheck="false">
        <select data-fm="${i}"><option value="rw" ${f.mode==='rw'?'selected':''}>read-write</option><option value="ro" ${f.mode==='ro'?'selected':''}>read-only</option></select>
        <button class="endbtn" aria-label="Remove this folder" onclick="handsFolder(${i})">✕</button></div>`).join('')||'<p class="mut tlk-why">No folders yet, so the file tools can\'t reach anything.</p>'}</div>
      <div class="tlk-actions"><button class="endbtn" onclick="handsFolder(-1,'')">＋ Folder</button>
        <button class="endbtn" onclick="handsFolder(-1,'@workspace')">＋ Workspace</button>
        <button class="endbtn" onclick="handsFolder(-1,'*')">＋ Anywhere the machine allows</button></div></div>
    <div class="hands-sec"><b>Web</b>
      <select id="he-web"><option value="any" ${webMode==='any'?'selected':''}>Any address</option><option value="none" ${webMode==='none'?'selected':''}>No web</option><option value="list" ${webMode==='list'?'selected':''}>Only these addresses</option></select>
      ${webMode==='list'?`<textarea id="he-weblist" rows="3" placeholder="https://api.github.com/*">${esc((s.web||[]).join('\n'))}</textarea>`:''}</div>
    <div class="hands-sec"><b>MCP servers</b>
      <select id="he-mcp"><option value="all" ${mcpMode==='all'?'selected':''}>Every server</option><option value="some" ${mcpMode==='some'?'selected':''}>Only these</option><option value="none" ${mcpMode==='none'?'selected':''}>None</option></select>
      ${mcpMode==='some'?((d.mcp||[]).length?`<div class="hands-tools">${d.mcp.map(m=>`<label class="tlk-chk"><input type="checkbox" data-mcp="${esc(m)}" ${s.mcp.includes(m)?'checked':''}><span>${esc(m)}</span></label>`).join('')}</div>`:'<p class="mut tlk-why">No MCP servers are set up on this machine yet.</p>'):''}</div>
    <div class="tlk-actions"><button class="pact" onclick="handsSave()">Save</button><button class="endbtn" onclick="HANDS.edit=null;renderHands()">Cancel</button></div>
  </div>`;
  el.querySelectorAll('input[name="he-tm"]').forEach(r=>r.onchange=()=>{handsCollect();HANDS.edit.spec.tools=r.value==='all'?['*']:[];handsPaintEditor()});
  el.querySelector('#he-web').onchange=()=>{handsCollect();const v=el.querySelector('#he-web').value;HANDS.edit.spec.web=v==='list'?[]:v;handsPaintEditor()};
  el.querySelector('#he-mcp').onchange=()=>{handsCollect();const v=el.querySelector('#he-mcp').value;HANDS.edit.spec.mcp=v==='all'?['*']:[];if(v==='some'&&!(d.mcp||[]).length)HANDS.edit.spec.mcp=[];HANDS.edit._mcpSome=v==='some';handsPaintEditor()};
  el.querySelectorAll('input[data-tool]').forEach(c=>c.onchange=()=>{handsCollect();handsPaintEditor()});
  if(HANDS.edit._mcpSome)el.querySelector('#he-mcp').value='some';
}
function handsCollect(){
  const el=document.getElementById('hands-ed');if(!el||!HANDS.edit)return;
  const e=HANDS.edit,s=e.spec;
  const nm=el.querySelector('#he-name');if(nm&&!e.exists)e.name=nm.value.trim();
  e.description=(el.querySelector('#he-desc')||{}).value||'';
  if(!s.tools.includes('*')){
    const ticked=[...el.querySelectorAll('input[data-tool]')].filter(c=>c.checked).map(c=>c.dataset.tool);
    if(el.querySelector('input[data-tool]'))s.tools=ticked;
  }
  s.folders=s.folders.map((f,i)=>({path:((el.querySelector(`[data-fi="${i}"]`)||{}).value||f.path).trim(),
    mode:(el.querySelector(`[data-fm="${i}"]`)||{}).value||f.mode}));
  const wl=el.querySelector('#he-weblist');
  if(wl)s.web=wl.value.split('\n').map(x=>x.trim()).filter(Boolean);
  const mc=[...el.querySelectorAll('input[data-mcp]')];
  if(mc.length)s.mcp=mc.filter(c=>c.checked).map(c=>c.dataset.mcp);
}
function handsFolder(i,add){
  handsCollect();const f=HANDS.edit.spec.folders;
  if(i<0)f.push({path:add||'',mode:add==='@workspace'?'ro':'rw'});else f.splice(i,1);
  handsPaintEditor();
}
async function handsSave(){
  handsCollect();const e=HANDS.edit;
  if(!e.name){toast('give it a name');return}
  const spec={...e.spec,folders:e.spec.folders.filter(f=>f.path)};
  if(Array.isArray(spec.web)&&!spec.web.length)spec.web='none';
  const r=await teamApi('/api/hands/'+encodeURIComponent(e.name),'PUT',{spec,description:e.description});
  if(r){toast(e.name+': '+r.profile.summary);HANDS.edit=null;renderHands();if(document.getElementById('agents-list'))renderAgentsList()}
}
async function handsDelete(name){
  if(!await osConfirm('Delete the executor “'+name+'”?','Any agent using it goes back to the default executor.',{danger:true,confirmText:'Delete'}))return;
  const r=await teamApi('/api/hands/'+encodeURIComponent(name),'DELETE');
  if(r){toast('deleted'+(r.moved_to_default?'. '+r.moved_to_default+' agent(s) moved to default':''));renderHands()}
}

/* ---------------- Agents: the lead, the others, and their hands ---------------- */
async function setAgentHands(key,profile){
  const r=await teamApi('/api/agents/'+encodeURIComponent(key)+'/hands','PUT',{profile});
  if(r){toast((key==='@agent'?(cfg.agent_name||'Your agent'):key)+' now works with “'+r.profile+'”');renderAgentsList();renderAgentsGraph()}
}
async function renderAgentsList(){
  const box=document.getElementById('agents-list');if(!box)return;
  try{AGENTS.data=await apiJSON('/api/agents')}catch(e){
    // the editor saves through /api/subagents, which is older than this list: adding an
    // agent must not depend on the overview having loaded
    box.innerHTML='<p class="mut">could not load agents: '+esc(e.message)+'</p>'
      +'<div class="tlk-actions"><button class="pact" onclick="agentEdit(\'\')">＋ New agent</button></div>';return}
  if(!AGENTS.models||Date.now()-(AGENTS.modelsAt||0)>60000)try{AGENTS.modelsAt=Date.now();AGENTS.models=(((await brainChoices())||{}).models)||[]}catch(e){AGENTS.models=[]}
  const d=AGENTS.data,profs=d.profiles||[];
  const opts=cur=>profs.map(p=>`<option value="${esc(p.name)}" ${p.name===cur?'selected':''}>${esc(p.name)}</option>`).join('');
  const lead=d.agents.find(a=>a.master);
  if(lead){
    const lh=document.getElementById('s-lead-hands');
    if(lh)lh.innerHTML=opts(lead.hands.name);
  }
  const others=d.agents.filter(a=>!a.master);
  /* Grouped by company and department (topology.logical, the same tree as the logical map):
     asked for as "agents should be in different companies, or in the default company". */
  let topo=null;try{topo=await apiJSON('/api/network/logical')}catch(e){}
  const byName=Object.fromEntries(others.map(a=>[a.name.toLowerCase(),a]));
  const seen=new Set(),sections=[];
  ((topo&&topo.companies)||[]).forEach(c=>{
    const parts=[];
    (c.departments||[]).forEach(dp=>{const as=(dp.people||[]).map(p=>byName[p.name.toLowerCase()]).filter(Boolean);
      as.forEach(a=>seen.add(a.name.toLowerCase()));if(as.length)parts.push({dept:dp,agents:as})});
    const loose=[...(c.people||[]),...(c.auditor&&!sections.some(x=>x.hasAud)?[c.auditor]:[])]
      .map(p=>byName[p.name.toLowerCase()]).filter(a=>a&&!seen.has(a.name.toLowerCase()));
    loose.forEach(a=>seen.add(a.name.toLowerCase()));
    if(parts.length||loose.length)sections.push({co:c,parts,loose,hasAud:!!c.auditor});
  });
  const rest=others.filter(a=>!seen.has(a.name.toLowerCase()));
  if(rest.length)sections.push({co:{name:'Default company',default:true},parts:[],loose:rest});
  const coHead=c=>`<div class="ag-co"><b>▦ ${esc(c.name)}</b>${c.default?' <span class="mut">agents in no company</span>'
    :c.open?' <span class="brainchip">open</span>':` <button class="endbtn" onclick="agentsOpenCompany('${jsq(c.id)}')">Open it</button>`}</div>`;
  const body=sections.map(sc=>coHead(sc.co)+sc.parts.map(pt=>`<div class="ag-dept"><span>${esc(pt.dept.name)}</span>${pt.dept.head?` <small class="mut">head: ${esc(pt.dept.head)}</small>`:''}</div>`
      +pt.agents.map(agCardHTML).join('')).join('')+(sc.loose.length&&sc.parts.length?'<div class="ag-dept"><span>In no department</span></div>':'')
      +sc.loose.map(agCardHTML).join('')).join('');
  // The way to add one is in the list's own header, where the eye starts — it sat at
  // the very end of a long list, against the last card, off screen when the page opened
  box.innerHTML=`<div class="pgroup"><div class="ag-head"><h3>Your agents</h3>
      <button class="pact ag-new" onclick="agentEdit('')">＋ New agent</button></div>
    <div class="ghint">${esc(cfg.agent_name||'Your agent')} hands work to these, by company and department. ${pInfo('Each one has its own soul, brain, executor, permissions and skills. Companies and departments are set up in the Office’s Company panel.')}</div>
    ${body||'<div class="ghint mut">No other agents yet. Press ＋ New agent and describe one in a sentence.</div>'}
    <div class="tlk-actions"><button class="endbtn" onclick="openApp('office');setTimeout(()=>{if(typeof officeCompany==='function')officeCompany(true)},900)">Companies and departments…</button></div></div>`;
}
async function agentsOpenCompany(id){
  try{await apiJSON('/api/companies/active',{method:'PUT',headers:{'content-type':'application/json'},body:JSON.stringify({id})});
    toast('✓ opened');renderAgentsList()}catch(e){toast(String(e.message||e),{kind:'err'})}
}
/* The model an agent answers on, chosen on its card. It was text here and a picker only under
   Agents → Models, reported as "for the agents why can't I change the model". The same route as
   that tab (PUT /api/subagents/{name}/brain), so the server still refuses a model it can't run. */
function agBrainPick(a){
  if(a.master)return `${esc(a.brain.provider_name)} · ${esc(a.brain.short)}`;
  const ms=(AGENTS.models||[]),pin=a.pin||'';
  const opts=[{id:'',name:'This machine’s brain'},...ms];
  if(pin&&!ms.some(m=>m.id===pin))opts.push({id:pin,name:pin+' · not available now'});
  return `<select aria-label="Brain for ${esc(a.name)}" onchange="agSetBrain('${jsq(a.key)}',this.value)">${opts.map(m=>
    `<option value="${esc(m.id)}"${m.id===pin?' selected':''}>${esc(m.name||m.id)}</option>`).join('')}</select>`;
}
async function agSetBrain(name,model){
  const r=await fetch('/api/subagents/'+encodeURIComponent(name)+'/brain',{method:'PUT',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({model})}).then(r=>r.json()).catch(()=>({error:'the server did not answer'}));
  if(r.error){toast(r.error,{kind:'err'})}else toast(name+' now answers on '+((r.brain||{}).provider_name||'this machine’s brain'));
  renderAgentsList();if(typeof paintTeamBrains==='function')paintTeamBrains();
}
function agCardHTML(a){
  const opts=cur=>((AGENTS.data||{}).profiles||[]).map(p=>`<option value="${esc(p.name)}" ${p.name===cur?'selected':''}>${esc(p.name)}</option>`).join('');
  {const au=a.authority,fams=Object.entries(au.families||{});
      return `<div class="ag-card">
      <div class="ag-h"><button class="ag-face" onclick="avatarEdit('${jsq(a.key)}')" title="Change how ${esc(a.name)} looks" aria-label="Change how ${esc(a.name)} looks">${avatarImg(a.key,'av-tool')}</button><b>${esc(a.name)}</b>${a.builtin?'<span class="brainchip">built in</span>':''}
        <span class="sp"></span>${a.key==='@agent'?'':`<button class="endbtn" onclick="testSubagent('${jsq(a.key)}')" title="Try it in chat: @${esc(a.key)}">Try it</button>${
          (typeof USERS!=='undefined'&&(USERS.me||{}).multiuser)?`<button class="endbtn" onclick="usersShare('agent','${jsq(a.key)}')" title="Share a copy with everybody on this machine">Share</button>`:''}<button class="endbtn" onclick="agentDelete('${jsq(a.key)}')">Delete</button>`}<button class="endbtn" onclick="agentEdit('${jsq(a.key)}')">Edit</button></div>
      ${a.soul?`<div class="mut ag-soul">${esc(a.soul)}</div>`:''}
      <div class="ag-rows">
        <div><span class="ag-k">Look</span><button class="endbtn" onclick="avatarEdit('${jsq(a.key)}')">Change…</button><button class="endbtn" onclick="avatarDesignAsk('${jsq(a.key)}')">✦ Describe it</button></div>
        <div><span class="ag-k">Brain</span>${agBrainPick(a)} <span class="mut">${a.brain.note?esc(a.brain.note):'answers on '+esc(a.brain.provider_name)+' · '+esc(a.brain.short)}</span></div>
        <div><span class="ag-k">Executor</span><select aria-label="Executor for ${esc(a.name)}" onchange="setAgentHands('${jsq(a.key)}',this.value)">${opts(a.hands.name)}</select> <span class="mut">${esc(a.hands.summary)}</span></div>
        <div><span class="ag-k">Permissions</span>autonomy ${esc(au.autonomy)}${au.allow||au.deny?` · ${au.allow} allowed, ${au.deny} refused`:' · nothing granted yet, so it asks'}${fams.length?' <span class="mut">('+fams.map(([k,v])=>esc(k)+' '+v.allow+(v.deny?'/'+v.deny+'✗':'')).join(', ')+')</span>':''}${au.in_missions?` <span class="mut">· ${au.in_missions} more inside missions</span>`:''}
          <button class="endbtn" onclick="openApp('permissions')">Open</button></div>
        <div><span class="ag-k">Skills</span>${(a.skills||[]).length?a.skills.map(x=>`<span class="brainchip">${esc(x)}</span>`).join(' '):'<span class="mut">none</span>'}</div>
        ${a.asks.length||a.blocked.length?`<div><span class="ag-k">May ask</span>${a.asks.map(esc).join(', ')||'<span class="mut">nobody without asking you</span>'}${a.blocked.length?` <span class="mut">· blocked: ${a.blocked.map(esc).join(', ')}</span>`:''}</div>`:''}
        ${a.missions.length?`<div><span class="ag-k">Missions</span>${a.missions.map(esc).join(', ')}</div>`:''}
        ${(a.links||[]).filter(l=>l.they_may_ask||(l.their_missions||[]).length).map(l=>`<div><span class="ag-k">${esc(l.label)}</span>may ask it${l.standing?` · ${l.standing} standing permission${l.standing===1?'':'s'}`:''}${(l.their_missions||[]).length?' · their missions: '+l.their_missions.map(esc).join(', '):''}</div>`).join('')}
      </div></div>`}
}
async function agentDelete(name){
  if(!await osDialog({title:'Delete @'+name+'?',message:'Its soul, tools and permissions go. What it wrote stays, and a mission that hands it work will say it is missing.',confirmText:'Delete',danger:true}))return;
  try{
    const row=((await apiJSON('/api/subagents')).subagents||[]).find(x=>x.name===name);
    if(!row)throw new Error('there is no @'+name+' any more');
    await apiJSON('/api/subagents/'+encodeURIComponent(row.id),{method:'DELETE'});toast('@'+name+' is gone');
  }catch(e){toast(e.message||'could not delete it',{kind:'err'})}
  renderAgentsList();renderAgentsGraph();
}
async function agentEdit(name){
  // the Missions editor's wizard, borrowed: one way to define an agent, not two
  try{const sa=await fetch('/api/subagents').then(r=>r.json());
    window.__subagents=Object.fromEntries((sa.subagents||[]).map(s=>[s.name,s]))}catch(e){}
  if(typeof openSAW!=='function'){toast('the agent editor is not available');return}
  openSAW(name||null,{onSaved:()=>{renderAgentsList();renderAgentsGraph();refreshApp('spaces')},onCancel:()=>{}});
}

/* ---------------- the map ----------------
   The zoomable map (24s-zmap.js) over topology.logical: the lead, companies, departments and
   every agent, each opening to its executor, brain, tools, skills, permissions and missions.
   It was every agent, brain, executor, skill and mission drawn at once: 2,448 curves on a
   1034x2794 sheet on the owner's hub, unreadable, and it made the desktop flicker. */
async function renderAgentsGraph(){
  const box=document.getElementById('agents-graph');if(!box)return;
  let tree;try{tree=await apiJSON('/api/network/logical')}catch(e){box.textContent='could not load the map: '+e.message;return}
  // who may ask whom, drawn as lines between the agents on a ring (the same cells as
  // Working together's grid, fabric.matrix): asked for as "the map should also show which
  // agent can talk to what agent"
  let talk=null;try{talk=await apiJSON('/api/team/matrix')}catch(e){}
  // inside a company the map draws THAT company's rules: its own cells over the Default
  // company's, and its own mode (fabric.matrix(company=), what the gate reads there)
  const talkBy={};
  await Promise.all((tree.companies||[]).filter(c=>c.id).map(async c=>{
    try{const m=await apiJSON('/api/team/matrix?company='+encodeURIComponent(c.id));
      talkBy[c.id]={talk:m.talk,agents:m.agents,cells:{...(m.base||{}),...(m.cells||{})}}}catch(e){}}));
  zmMount(box,zmLogical(tree),{label:'Your agents',talk,talkBy});
}
