/* ================= Companies, on the kit =================
   Asked for as "Spaces and Companies, we need to start thinking like it's one, I should be able to manage agents from
   there", then "even fix the company look and feel". A company opens as what it is: a box with its departments in it and
   its people sitting there (kRooms), one sentence saying how it stands, and the box to give it work. Below: what is in
   hand, each department with its people, and the doors to how it runs.

   Nothing is decided here. People and departments are company.people_view, tasks and counts company.stats and board (the
   open company only: a parked one has nothing running), and every control is a door that existed: agentEdit, spcoPeople,
   /api/company/task, companyTodo, fgWatch, Settings → Companies. TUI: `bento company`. A phone gets the same page. */
var COPG=(typeof COPG==='object'&&COPG)||{sel:'',dept:'',task:''};
function coFaceSrc(n){return avatarSrc(n)}
function coRooms(c,live){
  const busy=new Set(((live&&live.board.tasks)||[]).filter(t=>t.status==='in_progress').map(t=>String(t.who||'').toLowerCase()));
  const st=n=>((live&&live.departments)||[]).find(x=>x.name===n)||{};
  return (c.departments_list||[]).map(d=>({name:d.name,tint:d.hex,note:st(d.name).doing?kCount(st(d.name).doing,'task in hand','tasks in hand'):'',
    people:d.people.map(p=>({src:coFaceSrc(p.name),busy:busy.has(p.name.toLowerCase())}))}))
    .concat([{name:agentName(),tint:'var(--acc)',people:[{src:coFaceSrc('@agent')}],note:''}]);
}
/* how it stands, in one sentence made of counts */
function coStands(c,live){
  const n=(c.departments_list||[]).reduce((s,d)=>s+d.people.length,0),b=(live&&live.board.counts)||{};
  if(!(c.departments_list||[]).length)return c.name+' has no departments yet.';
  if(b.waiting)return b.waiting===1?'One thing at '+c.name+' waits for you.':kNumWord(b.waiting)+' things at '+c.name+' wait for you.';
  if(b.in_progress)return b.in_progress===1?c.name+' has one task in hand.':c.name+' has '+kNumWord(b.in_progress).toLowerCase()+' tasks in hand.';
  if(c.active)return kNumWord(n)+(n===1?' person':' people')+' at '+c.name+', ready for work.';
  return c.name+' is closed for now.';
}
function kNumWord(n){return ['No','One','Two','Three','Four','Five','Six','Seven','Eight','Nine','Ten','Eleven','Twelve'][n]||String(n)}
var CO_ST={in_progress:['Working','acc'],waiting:['Waits for you','warn'],done:['Done','ok'],failed:['Failed','err'],scheduled:['Scheduled',''],stale:['Stopped answering','warn'],stopped:['Stopped',''],todo:['To do','']};
function coTaskRow(t){
  const [w,tone]=CO_ST[t.status]||[t.status,''],who=t.who?kFace(coFaceSrc(t.who)):kMark('zap','','sm');
  const meta=[kChip(w,tone)];
  if(t.status==='todo')meta.push(kBtn('Start it',()=>companyTodo(t.todo,false),{size:'sm'}),kBtn('Not now',()=>companyTodo(t.todo,true),{size:'sm',kind:'quiet'}));
  const ap=(t.approvals||[]).length;
  return kRow({lead:who,title:t.task,sub:[t.department,t.who,t.status==='scheduled'?companyWhen(t.next_at):companyAgo(t.finished_at||t.started_at)].filter(Boolean).join(' · '),meta,
    on:t.status==='todo'?null:ap?()=>companyReview(t.approvals):t.in_brief&&t.status==='waiting'?()=>openApp('brief'):t.run_id?()=>fgWatch(t.run_id):null});
}
function coDept(c,d,live){
  const s=((live&&live.departments)||[]).find(x=>x.name===d.name)||{};
  const people=d.people.map(p=>kRow({lead:kFace(coFaceSrc(p.name)),title:p.name,sub:p.title||p.about||'',meta:p.head?[kChip('Head')]:[],on:()=>agentEdit(p.name),noChev:true}));
  return kCard({tint:d.hex,title:d.name,sub:d.about||'',side:kBtn('People',()=>spcoPeople(c.id||'',d.name),{size:'sm',kind:'quiet',icon:'plus',title:'Add or take out people in '+d.name}),
    foot:[s.waiting?kChip(s.waiting+' waiting for you','warn'):null,s.doing?kChip(s.doing+' in hand','acc'):null,s.done?kChip(s.done+' done this week','ok'):null,s.failed?kChip(s.failed+' failed','err'):null].filter(Boolean)},
    people.length?kKids(kEl('div','k-list'),people):kText('Nobody here yet.'));
}
/* give it work: the department is a tap, the words are yours */
function coWork(c){
  const ds=c.departments_list||[];if(!c.active||!ds.length)return null;
  if(!ds.find(d=>d.name===COPG.dept))COPG.dept=ds[0].name;
  const box=kInput({rows:2,label:'What should they do?',value:COPG.task,placeholder:companyHint(COPG.dept),on:v=>{COPG.task=v}});box.maxLength=2000;box.dataset.coWork='1';
  const said=kText('');said.hidden=true;
  const send=async()=>{const t=box.value.trim();if(t.length<3)return box.focus();
    go.disabled=true;
    try{const j=await apiJSON('/api/company/task',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({department:COPG.dept,task:t})});
      if(j.error)throw new Error(j.error);COPG.task='';box.value='';kUsed(box);toast(COPG.dept+' is on it');refreshApp('spaces')}
    catch(e){said.textContent=e.message||String(e);said.hidden=false}finally{go.disabled=false}};
  box.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();send()}});
  const go=kBtn('Give it to '+COPG.dept,send,{kind:'primary',icon:'send'});
  return kSec({title:'Give it work'},kCard({},ds.length>1?kSeg(ds.map(d=>({value:d.name,label:d.name})),COPG.dept,v=>{COPG.dept=v;refreshApp('spaces')}):null,box,kBar({},go,said)));
}
/* how it runs: each row is a section of Settings → Companies, opened on this company */
function coRuns(c){
  const to=(sub)=>()=>{if(typeof COSET!=='undefined')COSET.sel=c.id||'';placeSettings('companies',sub)()};
  const row=(icon,title,sub,on)=>({lead:kMark(icon,'','sm'),title,sub,on});
  return kSec({title:'How it runs'},kList([
    row('k_flag','Goal and principles',c.objective||'No goal yet. Say what it is for.',to('About')),
    row('team','Working together','Who may ask whom, and how firmly work is handed over',to('Working together')),
    row('folder','Folders','What its people may read and write',to('Folders')),
    row('k_layout','Its desktop','The scene and theme while it’s open',to('Desktop')),
    row('layers','Its office','Design the rooms and departments',()=>spcoOffice(c.id||c.name,c.active,c.name)),
    row('k_out','Share it','Put its people, look and work on the Bento Registry. Memories and keys never go.',()=>regPublishFrom('company',c.id||''))]));
}
function coPage(c,live){
  const n=(c.departments_list||[]).reduce((s,d)=>s+d.people.length,0),tasks=((live&&live.board.tasks)||[]);
  const order={waiting:0,in_progress:1,todo:2,stale:3,scheduled:4,failed:5,stopped:6,done:7},hand=[...tasks].sort((a,b)=>(order[a.status]??9)-(order[b.status]??9)).slice(0,6);
  const bare=!(c.departments_list||[]).length;
  return [
    kHead({pic:kRooms(coRooms(c,live)),say:true,eyebrow:c.active?'Open now':'Kept as you left it',title:coStands(c,live),sub:c.about||'',
      facts:bare?[]:[kCount((c.departments_list||[]).length,'department','departments'),kCount(n,'person','people'),c.missions?kCount(c.missions,'mission','missions'):''].filter(Boolean),
      actions:[c.active?(bare?kBtn('Set up its departments',()=>spcoOffice(c.id||c.name,true,c.name),{kind:'primary',icon:'plus'}):null):kBtn('Open '+c.name,()=>spcoOpen(c.id||c.name,c.name),{kind:'primary'}),
        bare?null:kBtn('Add someone',()=>spcoPeople(c.id||'',''),{icon:'plus'})].filter(Boolean)}),
    coWork(c),
    hand.length?kSec({title:'In hand and lately',sub:tasks.length>hand.length?'The newest '+hand.length+' of '+tasks.length+'.':''},kList(hand.map(coTaskRow))):null,
    bare?null:kSec({title:'Its people'},kGrid(310,(c.departments_list||[]).map(d=>coDept(c,d,live)))),
    coRuns(c)];
}
function coSpaces(plain,cur){
  const row=s=>kRow({lead:kMark(s.id?'folder':'k_flag','','sm'),title:s.name,sub:s.description||'',meta:s.id===cur?[kChip('You’re working here','ok')]:[kBtn('Work here',()=>switchSpace(s.id),{size:'sm'}),
    ...(s.id?[kBtn('Archive',()=>spaceDispose(s.id,'archive'),{size:'sm',kind:'quiet',title:'Stop offering it. Nothing is deleted.'}),kBtn('Share with everything',()=>spaceDispose(s.id,'global'),{size:'sm',kind:'quiet',title:'Move what it holds to the Default company'}),
      kBtn('Delete',()=>spaceDispose(s.id,'delete'),{size:'sm',kind:'quiet'})]:[])]});
  return kSec({title:'Spaces',sub:'A place for one piece of work, with its own chats and memory.',actions:[kBtn('New space',()=>newSpace(),{size:'sm',icon:'plus'})]},
    kList([{id:'',name:'Default company',description:'What’s true whatever you work on. Every company and space can see it.'},...plain].map(row)));
}
async function renderSpaces(body){
  const keep=kKeep(body),old=body.querySelector('[data-companies]'),top=old?old.scrollTop:0;
  await loadSpaces(true);
  let d=null,live=null;
  try{[d,live]=await Promise.all([apiJSON('/api/companies/people'),apiJSON('/api/company').catch(()=>null)])}catch(e){}
  if(typeof avatarsLoad==='function')try{await avatarsLoad()}catch(e){}
  if(!body.isConnected)return;
  SPCO.data=d;
  const cur=activeSpace(),cos=(d&&d.companies)||[],free=(d&&d.free)||[],inCo=new Set(cos.map(c=>c.space_id).filter(Boolean));
  const plain=(SPACES.list||[]).filter(s=>!inCo.has(s.id)),open=cos.find(c=>c.active);
  const c=cos.find(x=>(x.id||x.name)===COPG.sel)||open||cos[0];
  const get=()=>[kBtn('New company',()=>spcoNew(),{kind:cos.length?'':'primary',icon:'plus'}),kBtn('Get one from the Registry',()=>spcoGet(),{kind:'quiet'})];
  const root=kRoot(kPage({},
    cos.length>1?kTabs(cos.map(x=>({id:x.id||x.name,label:x.name})),c.id||c.name,id=>{COPG.sel=id;refreshApp('spaces')}):null,
    c?coPage(c,c.active?live:null):kHead({pic:kRooms([{name:agentName(),tint:'var(--acc)',people:[{src:coFaceSrc('@agent')}]},...free.slice(0,5).map(f=>({name:f.name,people:[{src:coFaceSrc(f.name)}]}))]),say:true,
      title:'Give your agents a company.',sub:'Departments with a head, people who hand work to each other, and a goal they all work to.',actions:get()}),
    free.length?kSec({title:c?'In no company':'Your agents',sub:c?'They work for you directly.':''},kGrid(260,free.map(f=>kCard({mark:kFace(coFaceSrc(f.name),true),title:f.name,sub:f.about||'',on:()=>agentEdit(f.name),label:'Open '+f.name})))):null,
    c?kBar({},...get(),kBtn('New agent',()=>agentEdit(''),{kind:'quiet'})):null,
    coSpaces(plain,cur)));
  root.dataset.companies='1';body.replaceChildren(root);root.scrollTop=top;if(keep)keep(body);
}
