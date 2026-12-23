/* ================= Missions, Flows (agentos/recordings.py) =================
   Steps that run the same way every time: browser steps you recorded, code, a question for one of
   your agents, an app, a message. Two views: the flows, and one flow open with its steps, adding one,
   and what plays it. The Web window's own panel (04h-recordings.js) lists the same recordings while
   you record; this is where a flow is built and read. State they share is RCD: `steps` is the flow
   that's open, `plan` what the AI proposed.

   Built from the kit: text nodes only (a step's words come from pages and models), no class but the
   kit's. Every change is a recordings route; the page never sends a list of browser steps.
   Faces. GUI and SUI: this. TUI: `bento recordings`. */
var FLOWTAB={name:'',add:'code',at:-1,step:{},vals:{},making:false};

async function renderFlows(body){
  const seq=++JOBS.seq;
  if(!body.querySelector(':scope > .k'))jobPaint(body,jobTop(),kText('Reading\u2026'));
  const list=await rcdLoad(true);
  if(seq!==JOBS.seq||JOBS.tab!=='flows')return;
  const one=RCD.steps&&(list||[]).find(r=>r.id===RCD.steps);
  if(one)return flowOne(body,one);
  flowList(body,list||[]);
}
function flowOpen(id){if(RCD.steps!==id)Object.assign(FLOWTAB,{add:'code',at:-1,step:{},vals:{}});RCD.steps=id;refreshApp('jobs')}
function flowLast(r){return r.last&&r.last.at?(r.last.ok?'Last run took '+rcdTook(r.last.ms):'Last run stopped'):'Not run yet'}

function flowList(body,list){
  jobPaint(body,jobTop(kBtn('New flow',flowNew,{kind:'primary',icon:'plus'})),
    list.length?kGrid(300,...list.map(r=>kCard({on:()=>flowOpen(r.id),mark:{icon:'layers',tint:JOB_TINT},title:r.name,label:'Open '+r.name,
      sub:kCount(r.count,'step','steps')+((r.sites||[]).length?', on '+r.sites.slice(0,2).join(', '):''),
      foot:[kChip(flowLast(r)),(r.missions||[]).length?kChip('Played by '+kCount(r.missions.length,'mission','missions')):null,r.secret&&!(r.secrets||[]).every(x=>x.kept)?kChip('Stops for you to type','warn'):null].filter(Boolean)})))
      :kEmpty({icon:'layers',title:'No flows yet',body:'Name one and add its steps, or record what you do in the Web window.',action:kBtn('Make the first one',flowNew)}));
}
function flowNew(){
  let name='';
  const go=async()=>{if(FLOWTAB.making)return;FLOWTAB.making=true;const got=await rcdNew(name);FLOWTAB.making=false;if(got){sh.close();flowOpen(got.id)}};
  const sh=kSheet({title:'New flow',sub:'Give it a name you\u2019d say out loud. Its steps come next.',actions:[kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),kBtn('Make it',go,{kind:'primary'})]},
    kField('Name',kInput({max:60,placeholder:'Morning orders',on:v=>{name=v},enter:go})));
}

/* one flow: its steps in order, then adding one, then what plays it */
function flowOne(body,r){
  const vals=Object.keys(r.values||{});
  jobPaint(body,
    kHead({back:{label:'All flows',on:()=>flowOpen('')},title:r.name,mark:{icon:'layers'},tint:JOB_TINT,
      sub:'Runs the same way every time, with no AI deciding.',
      facts:[kCount(r.count,'step','steps'),...(r.sites||[]).slice(0,3),flowLast(r)],
      actions:[kBtn('Run it',()=>rcdRun(r.id,Object.fromEntries(vals.filter(k=>(FLOWTAB.vals[k]||'').trim()).map(k=>[k,FLOWTAB.vals[k]]))),{kind:'primary',icon:'zap',disabled:!r.count,title:r.count?'':'Add a step first'}),
        kBtn('Schedule it',()=>rcdSchedule(r),{icon:'clock'}),kBtn('X-ray',()=>stageXray({recording:r.id},'X-ray \u00b7 '+r.name),{title:'What runs where, on the Stage'})]}),
    vals.length?kSec({title:'What it types this time',sub:'Left empty, it uses what you typed when it was recorded.'},kCard({},kGrid(220,...vals.map(k=>
      kField(k,kInput({value:FLOWTAB.vals[k]||'',placeholder:r.values[k]||k,on:v=>{FLOWTAB.vals[k]=v}})))))):null,
    kSplit('1fr',
      kSec({title:'Its steps'},r.count?kFlow((r.steps||[]).map((s,i)=>({title:'Step '+(i+1),lines:[s],
        side:kBtn('Take out',()=>rcdDropStep(r,i),{size:'sm',kind:'quiet',title:'Take out step '+(i+1)})})))
        :kEmpty({icon:'layers',title:'No steps yet',body:'Add one here, or record it in the Web window.'}),
        flowSecrets(r),flowTrust(r)),
      kStack(flowAdd(r),flowPlan(r))),
    kSec({title:'What plays it'},(r.missions||[]).length?kList(r.missions.map(m=>kRow({lead:kMark('zap',JOB_TINT,'sm'),title:m,sub:'A mission',on:()=>jobStudio(m)})))
      :kText('No mission plays it yet. Schedule it puts it on a clock.')),
    kBar({end:true},kBtn('Remove this flow',async()=>{
      if(!await osDialog({title:'Remove \u201c'+r.name+'\u201d?',message:'The flow goes. Nothing it did is undone.',confirmText:'Remove',danger:true}))return;
      try{await apiJSON('/api/recordings/'+encodeURIComponent(r.id),{method:'DELETE'});flowOpen('')}catch(e){toast(e.message,{kind:'err'})}},{kind:'danger',icon:'k_trash'})));
}
function flowUrl(r,rest){return '/api/recordings/'+encodeURIComponent(r.id)+(rest||'')}

/* A step a person adds (recordings.WORK_KINDS), or browser steps recorded into this place. {last} in
   a step is the answer of the step before it. */
function flowAdd(r){
  const k=FLOWTAB.add,st=FLOWTAB.step,n=r.count||0,at=FLOWTAB.at<0||FLOWTAB.at>n?n:FLOWTAB.at;
  const inp=(key,label,ph,rows)=>kField(label,kInput({rows,value:st[key]||'',placeholder:ph,on:v=>{st[key]=v}}));
  const fields=k==='code'?[inp('code','Python','print(2 + 2)',5)]
    :k==='ask'?[inp('agent','Which agent','analyst'),inp('task','What to ask','Sum these up: {last}',3)]
    :k==='app'?[inp('app','Which app','My Day'),inp('service','Its action, if you know it','summary'),inp('input','What to give it','{last}',2)]
    :[kField('Where',kSelect([{value:'telegram',label:'Your Telegram'},{value:'whatsapp',label:'Your WhatsApp'},{value:'notify',label:'This screen'}],st.to||'telegram',v=>{st.to=v})),inp('text','What to send','{last}',2)];
  const add=kBtn('Add the step',async()=>{
    add.disabled=true;
    const step={kind:k,...st};if(k==='send'&&!step.to)step.to='telegram';
    try{await apiJSON(flowUrl(r,'/steps'),{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({at,step})});
      FLOWTAB.step={};FLOWTAB.at=-1;toast('\u2713 Added. A mission that plays it needs saving again.',{kind:'ok'});refreshApp('jobs')}
    catch(e){toast(e.message,{kind:'err'});add.disabled=false}},{icon:'plus'});
  return kSec({title:'Add a step',sub:'{last} is the answer of the step before it.'},kCard({},
    kSeg([{value:'code',label:'Code'},{value:'ask',label:'Agent'},{value:'app',label:'App'},{value:'send',label:'Message'}],k,v=>{FLOWTAB.add=v;FLOWTAB.step={};refreshApp('jobs')}),
    fields,
    n?kField('Where it goes',kSelect(Array.from({length:n+1},(_,i)=>({value:String(i),label:i===n?'At the end':'Before step '+(i+1)})),String(at),v=>{FLOWTAB.at=+v})):null,
    kBar({},add,kBtn('Record browser steps here',()=>rcdRecordInto(r,FLOWTAB.at<0?n:FLOWTAB.at),{icon:'globe',title:'Opens the Web window. What you do there goes into this flow at the place chosen above.'}))));
}

/* The AI proposes steps from your words, and nothing is saved until you add each one. A part in a web
   page comes back as words, never as clicks: your agent does it in the shared browser and adds what it
   did, on a card you answer. */
function flowPlan(r){
  const st=rcdPlanState(r.id);
  const card=kCard({},kInput({rows:3,max:2000,value:st.q,label:'What the flow should do',placeholder:'Every morning, get yesterday\u2019s orders from the shop\u2019s admin page and send me the total',on:v=>{st.q=v}}),
    kBar({},kBtn(st.busy?'Drafting\u2026':'Draft the steps',()=>rcdPlanAsk(r,st),{icon:'sparkles',disabled:st.busy})));
  if(st.items.length){
    card.append(kText('Proposed'+(st.by?' by '+st.by:'')+'. Nothing is added until you add it.'),
      kList(st.items.map((it,i)=>kRow({title:it.words||it.what||'',meta:[it.done?kChip(it.done,'ok'):it.kind==='browse'
        ?kBtn('Do it in the browser',()=>rcdPlanBrowse(r,st,i),{size:'sm',title:'Your agent does this in the Web window and asks you to sign in where a page needs it.'})
        :kBtn('Add',()=>rcdPlanAdd(r,st,i),{size:'sm'})]}))));
  }
  if(st.dropped.length)card.append(kText('Left out: '+st.dropped.slice(0,4).join('; ')));
  return kSec({title:'Or let the AI draft them',sub:'Say what it should do. You add the steps you like.'},card);
}

/* A password or code step: kept in your vault and typed for you, or typed by you each time. The value
   goes from this field to the vault and nowhere else. */
function flowSecrets(r){
  if(!(r.secrets||[]).length)return null;
  return kSec({title:'What only you know',sub:'A run stops for you to type it, unless your vault keeps it.'},...r.secrets.map(x=>{
    const name='Step '+(x.step+1)+': '+(x.field||'a password or a code');
    if(x.kept)return kCard({mark:{icon:'lock',tint:JOB_TINT},title:name,sub:'Your vault keeps it and types it for you.',side:kBtn('Forget it',async()=>{
      try{await apiJSON(flowUrl(r,'/secret/'+x.step),{method:'DELETE'});toast('Forgotten. A run asks you again.');refreshApp('jobs')}catch(e){toast(e.message,{kind:'err'})}},{size:'sm'})});
    const i=kSecret('Type it once to keep it');i.setAttribute('aria-label','What goes into '+(x.field||'this step'));
    const keep=async()=>{if(!i.value)return i.focus();
      try{await apiJSON(flowUrl(r,'/secret'),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({step:x.step,value:i.value})});kUsed(i);
        i.value='';toast('\u2713 Kept in your vault. A run types it for you.',{kind:'ok'});refreshApp('jobs')}catch(e){toast(e.message,{kind:'err'})}};
    i.onkeydown=e=>{if(e.key==='Enter'){e.preventDefault();keep()}};
    return kCard({mark:{icon:'lock',tint:'#64748b'},title:name,sub:'A run stops here for you to type it.'},i,kBar({},kBtn('Keep in my vault',keep,{size:'sm'})))}));
}
function flowTrust(r){
  if(!(r.commits||[]).length)return null;
  return kCheck('Don\u2019t ask before it presses '+r.commits.join(', '),r.trusted,v=>
    apiJSON(flowUrl(r),{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({trusted:v})}).catch(e=>toast(e.message,{kind:'err'})));
}
