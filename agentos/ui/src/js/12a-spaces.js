/* ================= spaces & timeline =================
   A space is a thing the user is working on. Everything it groups — conversations,
   memory, facts, assets, runs — is visible from inside it ALONGSIDE what is true
   everywhere; never instead of it. That is why the global scope is labelled
   "Everywhere" rather than "None": it is a real scope, not a missing value.

   `var`, not `let` — see the note at the top of 25a-gallery.js. */
var SPACES={list:[],active:{},loaded:false};
var tlKind='';
var tlSince=168;

function activeSpace(){return (SPACES.active||{}).gui||''}
function spaceById(id){return (SPACES.list||[]).find(s=>s.id===id)||null}
function spaceName(id){const s=spaceById(id);return s?s.name:'Default company'}

async function loadSpaces(force){
  if(SPACES.loaded&&!force)return SPACES;
  try{
    const d=await fetch('/api/spaces').then(r=>r.json());
    SPACES.list=d.spaces||[];SPACES.active=d.active||{};SPACES.loaded=true;
  }catch(e){}
  return SPACES;
}

/* ---- the menu-bar chip ---------------------------------------------------
   In SUI the menu bar is a layer-shell exclusive zone whose height the page
   MEASURES and reports to the host (00-sui.js). The chip is an inline element
   inside the existing band for exactly that reason: it must not change the
   band's height, and nothing here may hardcode one. */
function spaceChipHTML(){
  const id=activeSpace(),s=spaceById(id);
  const dot=s&&s.colour?`<span class="spdot" style="background:${esc(s.colour)}"></span>`:'';
  const name=s?((s.icon?s.icon+' ':'')+s.name):'Default company';
  // the name is its own span: on a narrow bar it is shortened with an ellipsis (menubarFit)
  return `<button class="spchip" onclick="spaceMenu(event)" title="${esc(name)}: the project you are working in. Memory and facts you save belong to it; what is true everywhere stays shared.">
    ${dot}<span class="spname">${esc(name)}</span></button>`;
}

async function paintSpaceChip(){
  const el=$('#mbspace');
  if(!el)return;
  await loadSpaces();
  // Only worth a chip once there is a choice to make — until the user has a
  // space, "Everywhere" is the only scope and the control would be decoration.
  el.innerHTML=(SPACES.list||[]).length?spaceChipHTML():'';
}

async function spaceMenu(ev){
  ev.stopPropagation();
  await loadSpaces(true);
  const cur=activeSpace();
  const tick=id=>(id===cur?'● ':'   ');
  const items=[{label:tick('')+'Default company',fn:()=>switchSpace('')}]
    .concat(SPACES.list.map(s=>({
      label:tick(s.id)+esc((s.icon?s.icon+' ':'')+s.name),
      fn:()=>switchSpace(s.id)})))
    .concat([null,
      {label:'New space…',fn:newSpace},
      {label:'Manage spaces',fn:()=>openApp('spaces')},
      {label:'Timeline',fn:()=>openApp('timeline')}]);
  showCtxItems(ev,items);
}

async function switchSpace(id){
  const r=await fetch('/api/spaces/activate',{method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({space_id:id,surface:'gui'})});
  if(!r.ok){toast('could not switch space');return}
  const d=await r.json();
  SPACES.active=Object.assign({},SPACES.active,{gui:id});
  toast(id?('working in '+d.name):'working everywhere');
  // everything that reads scoped data redraws; a new chat starts in the new space
  ['memory','profile','kg','gallery','timeline','logs','audit','spaces'].forEach(a=>refreshApp(a));
  paintSpaceChip();
}

async function newSpace(){
  const name=await osPrompt('Name the space',{placeholder:'e.g. Q3 launch',confirmText:'Create'});
  if(name===null||!name.trim())return;
  const description=await osPrompt('What is this space about?',
    {placeholder:'One line — the memory subsystem reads this to decide what belongs here',
     confirmText:'Create'});
  const r=await fetch('/api/spaces',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({name:name.trim(),description:(description||'').trim()})});
  if(!r.ok){toast('could not create the space');return}
  const d=await r.json();
  await loadSpaces(true);
  await switchSpace(d.id);
  refreshApp('spaces');
}

/* ---- the Spaces app: your companies, the people in them, and what each works on ----
   Asked for as "Spaces and Companies, we need to start thinking like it's one, I should be able
   to manage agents from there", and of Settings → Companies: "I can't even understand it is a
   company … exporting the company and importing from the registry should be possible from there".
   A company IS a space (its memory lives in its space_id), so here each company is drawn as one:
   a card in its office's own colours, its departments and people (a tap opens the agent's
   editor), and the doors to work there, open its office, publish it or get another one.
   Everything comes from /api/companies/people (company.people_view): nothing is decided here. */
var SPCO={data:null};
function spcoFace(name){
  // the one painter: the character's own face through avatarImg; a name it can't find gets its initial
  const img=typeof avatarImg==='function'?avatarImg(name,'spco-av'):'';
  return img||`<span class="spco-av spco-init" aria-hidden="true">${esc((name||'?').slice(0,1).toUpperCase())}</span>`;
}
function spcoPerson(p){
  return `<button class="spco-p" onclick="agentEdit('${jsq(p.name)}')" title="Edit ${esc(p.name)}">
    ${spcoFace(p.name)}<span class="spco-pt"><b>${esc(p.name)}${p.head?' <span class="spco-star" title="Head of the department">★</span>':''}</b>
    <span>${esc(p.title||p.about||'')}</span></span></button>`;
}
function spcoBand(c,o){
  // the company's own colours (its office style), its name big, what it does and its goal
  const lk=c.look||{},fl=lk.floor||[];
  const nd=c.departments_list?c.departments_list.length:(Array.isArray(c.departments)?c.departments.length:(c.departments||0));
  const np=c.people!=null?c.people:(Array.isArray(c.departments)?c.departments.reduce((s,x)=>s+(x.people||0),0):0);
  return `<div class="spco-band">
      <div class="spco-mark" aria-hidden="true">${esc((c.name||'?').slice(0,1).toUpperCase())}</div>
      <div class="spco-id">
        <div class="spco-kick">Company${c.active?' · <span class="spco-open">open</span>':''}${lk.label?' · '+esc(lk.label)+' office':''}</div>
        <h2>${esc(c.name)}</h2>
        ${c.about?`<p>${esc(c.about)}</p>`:''}
      </div>
    </div>
    ${c.objective?`<div class="spco-goal"><span>Goal</span>${esc(c.objective)}</div>`:''}
    <div class="spco-stats">
      <span><b>${nd}</b> department${nd===1?'':'s'}</span>
      <span><b>${np}</b> ${np===1?'person':'people'}</span>
      ${c.missions!=null?`<span><b>${c.missions}</b> mission${c.missions===1?'':'s'}</span>`:''}
    </div>`;
}
function spcoStyle(c){
  const lk=c.look||{},fl=lk.floor||[];
  return `--co-a:${esc(lk.accent||'#7c3aed')};--co-w:${esc(lk.wall||'#1e293b')};--co-f:${esc(fl[0]||lk.accent||'#64748b')}`;
}
function spcoCompany(c,cur){
  const here=c.active&&(!c.space_id||c.space_id===cur);
  const depts=c.departments_list||[];
  return `<section class="spco" style="${spcoStyle(c)}">
    ${spcoBand(c)}
    <div class="spco-depts">${depts.length?depts.map(d=>`<div class="spco-d" style="--d:${esc(d.hex)}">
        <div class="spco-dh"><b>${esc(d.name)}</b><span>${d.people.length} ${d.people.length===1?'person':'people'}</span></div>
        ${d.about?`<div class="spco-da">${esc(d.about)}</div>`:''}
        <div class="spco-ps">${d.people.map(spcoPerson).join('')||'<span class="mut">Nobody here yet.</span>'}</div>
      </div>`).join(''):`<div class="spco-none">No departments yet. Open the office and use Company to set them up, or describe the company and let your agent draft them.</div>`}</div>
    <div class="spco-acts">
      ${here?'<span class="spco-here">You are working here</span>':`<button class="pact" onclick="spcoOpen('${jsq(c.id||c.name)}','${jsq(c.name)}')">Work here</button>`}
      <button onclick="agentEdit('')">＋ New agent</button>
      <button onclick="spcoOffice('${jsq(c.id||c.name)}',${c.active?'true':'false'},'${jsq(c.name)}')">Departments in the office</button>
      <button onclick="placeSettings('companies')()">Settings</button>
      <button onclick="regPublishFrom('company','${jsq(c.id||'')}')" title="Share it on the Bento Registry: its people, look and work, never memories or keys">Export to the registry</button>
    </div>
  </section>`;
}
function spcoFree(list){
  if(!list.length)return '';
  return `<section class="spco spco-plain">
    <div class="spco-dh"><b>Agents in no company</b><span>${list.length}</span></div>
    <div class="spco-da">They work for you directly. Add them to a department in a company's office.</div>
    <div class="spco-ps">${list.map(spcoPerson).join('')}</div>
    <div class="spco-acts"><button onclick="agentEdit('')">＋ New agent</button></div>
  </section>`;
}
async function spcoOpen(id,name){
  try{const r=await fetch('/api/companies/active',{method:'PUT',headers:{'Content-Type':'application/json'},
      body:JSON.stringify(id?{id}:{name})});
    const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);
    toast(`✓ ${j.company.name} is open`);
    if(typeof officeLoad==='function')officeLoad();
    await loadSpaces(true);paintSpaceChip();refreshApp('spaces');
  }catch(e){toast('could not open it: '+(e.message||e),{kind:'err'})}
}
async function spcoOffice(id,active,name){
  // a company's departments are its office's rooms: open it there, then show the Company panel
  if(!active){await spcoOpen(id,name)}
  placeCompany()();
}
function spcoNew(){
  // Settings → Companies shows its form for a new company only when asked for one
  if(typeof COSET!=='undefined')COSET.adding=true;
  placeSettings('companies','New company')();
}
function spcoGet(){
  // the registry's company shelf, in the Store
  if(typeof REG!=='undefined'){REG.kind='company';REG.open=false}
  if(typeof STORE_TAB!=='undefined')STORE_TAB='registry';
  openApp('store');refreshApp('store');
}
async function renderSpaces(body){
  await loadSpaces(true);
  const cur=activeSpace();
  let d=null;
  try{d=await fetch('/api/companies/people').then(r=>r.ok?r.json():null)}catch(e){}
  if(typeof avatarsLoad==='function')try{await avatarsLoad()}catch(e){}
  SPCO.data=d;
  const cos=(d&&d.companies)||[];
  const coSpaces=new Set(cos.map(c=>c.space_id).filter(Boolean));
  const plain=(SPACES.list||[]).filter(s=>!coSpaces.has(s.id));
  const card=s=>`<div class="item">
    <div class="grow"><b>${s.icon?esc(s.icon)+' ':''}${esc(s.name)}</b>
      ${s.id===cur?'<span class="badge" style="margin-left:6px">active</span>':''}
      <div class="sub">${esc(s.description||'no description — the agent uses this to decide what belongs here')}</div></div>
    <button onclick="switchSpace('${jsq(s.id)}')" ${s.id===cur?'disabled':''}>Work here</button>
    <button title="stop offering this space; nothing is deleted" onclick="spaceDispose('${jsq(s.id)}','archive')">Archive</button>
    <button title="move everything in it to the shared scope" onclick="spaceDispose('${jsq(s.id)}','global')">Make shared</button>
    <button title="delete the space and everything scoped to it" onclick="spaceDispose('${jsq(s.id)}','delete')">✕</button></div>`;
  const pb=panelShell(body,{title:'Companies & spaces',sub:'your companies, the people in them, and what you work on',
    actions:`<button onclick="spcoGet()">Get a company</button><button onclick="newSpace()">New space</button><button class="pact" onclick="spcoNew()">＋ New company</button>`});
  pb.innerHTML=`<div class="spco-wrap">
    ${cos.map(c=>spcoCompany(c,cur)).join('')}
    ${cos.length?'':`<section class="spco spco-plain"><div class="spco-dh"><b>No company yet</b></div>
      <div class="spco-da">A company is a team of agents in departments, with its own goal, memory and office. Start one, or get one somebody published.</div>
      <div class="spco-acts"><button class="pact" onclick="spcoNew()">＋ New company</button><button onclick="spcoGet()">Get one from the registry</button></div></section>`}
    ${spcoFree((d&&d.free)||[])}
    <div class="ptitle spco-sec">Spaces</div>
    <div class="item"><div class="grow"><b>Shared context</b>
      ${cur===''?'<span class="badge" style="margin-left:6px">active</span>':''}
      <div class="sub">What is true about you whatever you work on. Always visible from inside every company and space.</div></div>
      <button onclick="switchSpace('')" ${cur===''?'disabled':''}>Work here</button></div>
    ${plain.map(card).join('')}
  </div>`;
}

/* Three dispositions, each its own button, each confirmed with what is actually
   in the space. A space must never be removed without saying what happens to
   its contents — silently orphaning a project's memory is unrecoverable. */
async function spaceDispose(id,contents){
  const s=spaceById(id);if(!s)return;
  const st=await fetch('/api/spaces/'+id+'/stats').then(r=>r.json()).catch(()=>({stats:{}}));
  const held=Object.entries(st.stats||{}).filter(([k,v])=>v>0)
    .map(([k,v])=>v+' '+k.replace(/_/g,' ')).join(', ')||'nothing';
  const WORDS={
    archive:['Archive "'+s.name+'"?','It holds '+held+'. Nothing is deleted or moved — the space just stops being offered, and you can bring it back.','Archive',false],
    global:['Move "'+s.name+'" into the shared scope?','Its '+held+' become true everywhere, mixed in with the rest. The space itself is removed. This cannot be undone.','Make shared',false],
    delete:['Delete "'+s.name+'" and everything in it?','This permanently removes '+held+'. This cannot be undone.','Delete everything',true],
  };
  const [title,message,confirmText,danger]=WORDS[contents]||WORDS.archive;
  if(!await osConfirm(title,message,{confirmText,danger}))return;
  const r=await fetch('/api/spaces/'+id+'?contents='+contents,{method:'DELETE'});
  if(!r.ok){toast('could not update the space');return}
  const d=await r.json().catch(()=>({}));
  if(activeSpace()===id&&contents!=='archive')await switchSpace('');
  await loadSpaces(true);
  toast(contents==='archive'?'archived — nothing was deleted'
       :contents==='global'?'moved to the shared scope':'deleted');
  refreshApp('spaces');
}

/* ---- the Timeline app ---------------------------------------------------
   Milestones, not messages. A timeline containing every message IS the message
   list, and there is already one of those. */
async function renderTimeline(body,w){
  const qs=new URLSearchParams();
  if(activeSpace())qs.set('space',activeSpace());
  if(tlKind)qs.set('kind',tlKind);
  if(tlSince)qs.set('since',String(Math.floor(Date.now()/1000-tlSince*3600)));
  const d=await fetch('/api/timeline?'+qs).then(r=>r.json()).catch(()=>({events:[]}));
  const KINDS=['','run','asset','memory','app_version','conversation','task','space'];
  const MARK={run:'▸',asset:'◧',memory:'◈',app_version:'⌾',conversation:'❯',task:'⏱',space:'▣'};
  const RANGE=[[24,'Today'],[168,'Week'],[720,'Month'],[0,'All']];
  const pb=panelShell(body,{
    title:'Timeline',
    sub:activeSpace()?esc(spaceName(activeSpace())):'everywhere',
    actions:`<span class="seg">${RANGE.map(([h,l])=>
        `<button class="${tlSince===h?'on':''}" onclick="tlRange(${h})">${l}</button>`).join('')}</span>
      <select onchange="tlSetKind(this.value)" style="flex:0 0 auto">
        ${KINDS.map(k=>`<option value="${k}" ${k===tlKind?'selected':''}>${k?k.replace(/_/g,' '):'everything'}</option>`).join('')}
      </select>`,
  });
  const ev=d.events||[];
  let day='',out='';
  ev.forEach(e=>{
    const dt=new Date(e.ts*1000),dd=dt.toLocaleDateString();
    if(dd!==day){day=dd;out+=`<div class="ptitle" style="margin-top:12px">${esc(dd)}</div>`}
    out+=`<div class="item"><span class="tlmark">${MARK[e.kind]||'•'}</span>
      <div class="grow">${esc(e.title||e.kind)}
        <div class="sub">${dt.toLocaleTimeString()} · ${esc(e.kind.replace(/_/g,' '))}</div></div></div>`;
  });
  pb.innerHTML=out||emptyBox('Nothing yet in this period',
    'The timeline records milestones — runs that finished, assets produced, memory learned, apps changed — not every message.');
  if(w)winTick(w,()=>refreshApp('timeline'),15000,{key:'timeline',now:false});
}
function tlSetKind(k){tlKind=k;refreshApp('timeline')}
function tlRange(h){tlSince=h;refreshApp('timeline')}
