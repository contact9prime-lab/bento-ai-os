/* ================= Mission Studio: a mission opened as App Studio opens an app =================
   missionview.py, GET /api/missions/{name}/detail; `bento job show` in a terminal. Asked for as "the
   mission doesn't have the layout that shows the executors like in App Studio … the permissions, the
   execution and what it does; today it is very vague in terms of the flow".
   Your missions down the side on a wide window, the mission part by part in the middle (when it starts,
   what it's told, the orchestrator, each agent, what it uses itself, where results go), three tabs, and
   the part you tap explained beside it, or in a sheet where there's no room beside it. Every permission
   sits with the part that holds it (`grants` keys on the master and on each agent), with its switch and
   what the ledger says it was used for.
   Built from the kit: text nodes only (the brief, a step's words and an agent's description are model
   or page text), no class but the kit's. State is `var`: 14a calls in before this file has run. */
var MSTUDIO={sel:'',tab:'flow',pick:'',d:null,runs:null,body:null,sheet:null,hist:null};

function jobStudio(name,parts){
  if(typeof JOBS==='undefined')return;
  // the people who work for a goal open on that goal; `parts` is it asking for the team and what they may do
  const own=typeof PURSUIT==='object'&&!parts?pursuitOf(name):null;if(own)return pursuitOpen(own.id);
  if(MSTUDIO.sel!==name){MSTUDIO.pick='';MSTUDIO.runs=null;MSTUDIO.d=null;MSTUDIO.tab='flow'}
  MSTUDIO.sel=name;JOBS.view='studio';JOBS.tab='run';JOBS.pick='';JOBS.want=null;JOBS.aiDraft=null;
  winRoom(openApp('jobs'),1300);   // three columns, as App Studio has
  refreshApp('jobs');
}
/* What a mission names can be opened from where it's named: an agent opens its editor, an app its
   window, a mission or department its studio, a flow its steps. A link is read off the permission by
   the server (missionview.link_of); a thing that's gone has none. */
function msOpen(l){
  if(!l)return;
  if(MSTUDIO.sheet)MSTUDIO.sheet.close();
  if(l.kind==='agent'&&typeof agentEdit==='function')return agentEdit(l.name);
  if(l.kind==='app'&&l.id)return openApp('ua_'+l.id);
  if(l.kind==='mission')return jobStudio(l.name);
  if(l.kind==='flow'){if(typeof RCD==='object')RCD.steps=l.id;JOBS.tab='flows';return refreshApp('jobs')}
}
function msLinkBtn(text,l){return kInLink(text,()=>msOpen(l),{agent:'Open this agent',app:'Open this app',mission:'Open this mission',flow:'Open this flow'}[l.kind]||'Open')}
/* `text` with the part that names `l` as a button, the rest as text nodes */
function msLinked(text,l){
  const span=kEl('div'),lab=l&&l.label?String(l.label):'',i=lab?text.indexOf(lab):-1;
  if(i<0){span.textContent=text;if(l)span.append(' ',msLinkBtn('Open',l));return span}
  span.append(text.slice(0,i),msLinkBtn(lab,l),text.slice(i+lab.length));return span}

async function msRender(body){
  MSTUDIO.body=body;
  const name=MSTUDIO.sel;
  if(!name||!JOBS.installed.some(j=>j.name===name)){JOBS.view='list';MSTUDIO.sel='';return renderJobs(body)}
  let d;
  try{d=await apiJSON('/api/missions/'+encodeURIComponent(name)+'/detail')}
  catch(e){jobPaint(body,kNote(String(e.message||e),'err'));return}
  if(MSTUDIO.sel!==name||JOBS.view!=='studio'||JOBS.tab!=='run')return;
  MSTUDIO.d=d;
  if(MSTUDIO.pick&&!msPartOK(d,MSTUDIO.pick))MSTUDIO.pick='';
  const beside=msBeside(body),pane=MSTUDIO.tab==='exec'?msExecutor(d):MSTUDIO.tab==='runs'?msRunsPane():kStack(msFlow(d),kBar({end:true},kBtn(d.draft&&!d.enabled?'Discard this draft':'Delete this mission',()=>msDelete(d),{kind:'danger',icon:'k_trash'})));
  const main=[msHead(d),kTabs([{id:'flow',label:'What it does'},{id:'exec',label:'Executor'},{id:'runs',label:'Runs'}],MSTUDIO.tab,t=>{MSTUDIO.tab=t;MSTUDIO.pick='';msRepaint()}),
    beside&&MSTUDIO.tab!=='exec'?kAside(kStack(pane),msInspector(d)):pane];
  jobPaint(body,JOBS.installed.length>1?kSide(JOBS.installed.map(j=>({value:j.name,title:j.title||j.name,sub:msNavWords(j)})),name,v=>{if(v!==MSTUDIO.sel)jobStudio(v)},...main):kStack(main));
  // where there's no room beside it, the part you tapped opens over the page, and stays right after a switch
  if(MSTUDIO.sheet&&!MSTUDIO.pick)MSTUDIO.sheet.close();
  else if(!beside&&MSTUDIO.pick)msSheet(d);
  if(MSTUDIO.tab==='runs')msLoadRuns(name);
}
function msBeside(body){return body.clientWidth>1000}
function msNavWords(j){const st=(j.last||{}).status||'';
  return j.running?'Running':!j.enabled?'Off':j.waiting?'Waiting for you':st?(st==='ok'?'Done ':'Failed ')+jobAgo((j.last||{}).at):'Not run yet'}
function msPartOK(d,p){
  if(['starts','told','master','own','delivers'].includes(p)||p.startsWith('run:'))return true;
  return p.startsWith('agent:')&&(d.roster||[]).some(m=>'agent:'+m.name===p);
}
/* repaint in place after a switch, a part added or a tab picked; the pick and the tab are kept */
function msRepaint(){if(MSTUDIO.body&&MSTUDIO.body.isConnected)msRender(MSTUDIO.body)}
function msPick(part){MSTUDIO.pick=MSTUDIO.pick===part?'':part;msRepaint()}
function msSheet(d){
  const kids=msPart(d);
  if(MSTUDIO.sheet){MSTUDIO.sheet.el.querySelector('.k-sheet-b').replaceChildren(...kids.body);return}
  const s=MSTUDIO.sheet=kSheet({title:kids.title,sub:kids.sub,onClose:()=>{MSTUDIO.sheet=null;if(MSTUDIO.pick){MSTUDIO.pick='';msRepaint()}}},...kids.body);
  return s;
}

/* who it is, what it does in a sentence or two, whether it's on, and the one thing to do next */
function msHead(d){
  const j=JOBS.installed.find(x=>x.name===d.name)||{};
  const sw=kBtn(d.enabled?'Turn off':'Turn on',async()=>{sw.disabled=true;await enableFlow(d.name,!d.enabled);msRepaint()},
    {kind:d.enabled?'':'primary',title:d.enabled?'Stops it and takes back its permissions':'Grants its permissions and lets it start by itself'});
  const run=j.kind==='desk'?null:kBtn('Run now',()=>jobRunNow(d.name),{kind:d.enabled?'primary':'',icon:'zap'});
  const dr=!d.enabled&&d.draft;
  return kStack(kHead({back:{label:'All missions',on:()=>{MSTUDIO.sel='';jobGo('list')}},tint:JOB_TINT,mark:{icon:JOB_ICON[d.recipe]||(j.kind==='desk'?'team':'zap')},say:true,
      pic:(j.people||[]).length?kRooms([{name:agentName(),note:'Hands out the work',tint:JOB_ROOM_TINTS[2],people:[{src:avatarSrc('@agent'),busy:j.running}]},
        ...(d.roster||[]).slice(0,5).map((m,i)=>({name:m.name,note:m.title||m.why||'',tint:JOB_ROOM_TINTS[(i*2+1)%6],people:[{src:avatarSrc(m.name),busy:j.running}]}))]):null,
      title:j.title||d.title||d.name,sub:d.summary+(d.tells&&!d.tells.muted?' It also tells you on '+d.tells.to.join(' and ')+'.':''),
      facts:[j.running?kChip('Running','acc',true):d.enabled?kChip('On','ok'):kChip('Off'),j.waiting?kChip('Waiting for you','warn'):null,((d.belongs||{}).project||{}).title===j.company?null:j.company||null,...belongsBack(d.belongs),d.name].filter(Boolean),
      actions:[run,sw,kBtn('Edit',()=>jobEdit(d.name),{title:'Change what it is told, its team and when it starts'}),
        kBtn('X-ray',()=>stageXray({mission:d.name},'X-ray \u00b7 '+(j.title||d.title||d.name)),{title:'What runs where, drawn on the Stage'}),j.kind==='desk'||pursuitOf(d.name)?null:kBtn(((PURSUIT.d||{}).joins||{})[d.name]?'Its goal':'Join a goal',()=>missionJoin(d.name,j.title||d.title||d.name)),phoneNewsBtn(d.tells,j.title||d.title||d.name,msRepaint)].filter(Boolean)}),
    j.waiting?kStack(kNote('It stopped to ask you something. Answer in the Brief and it carries on.','warn'),kBar({},kBtn('Open the Brief',()=>openApp('brief')))):null,
    dr&&(dr.notes||(dr.warnings||[]).length||(dr.agents_created||[]).length)?kCard({mark:{icon:'sparkles',tint:JOB_TINT},title:'Drafted for you',sub:'It holds nothing until you turn it on.'},
      kLines([dr.notes?'It assumed: '+dr.notes:'',...(dr.warnings||[]),(dr.agents_created||[]).length?'Agents made for it: '+dr.agents_created.join(', '):''])):null);
}

function msGrantsOf(d,keys){const by={};(d.grants||[]).forEach(g=>{by[g.key]=g});return (keys||[]).map(k=>by[k]).filter(Boolean)}
function msHolds(d,keys){
  const g=msGrantsOf(d,keys).filter(x=>x.effect!=='deny');
  const on=g.filter(x=>x.on!==false).length,u=(d.usage||{}).by_key||{},used=g.reduce((n,x)=>n+((u[x.key]||{}).used||0),0);
  return g.length?kCount(on,'permission','permissions')+(g.length-on?', '+(g.length-on)+' off':'')+(used?', used '+kCount(used,'time','times'):', not used yet'):'Holds no permissions of its own';
}
function msOwnParts(d){
  const P=d.parts||{},out=[];
  (P.sites||[]).forEach(s=>out.push('Works on '+s.site));
  (P.recordings||[]).forEach(r=>out.push('Plays the flow \u201c'+r+'\u201d'));
  (P.tools||[]).forEach(t=>out.push('Uses '+t+' itself'));
  (d.calls||[]).forEach(c=>out.push('May start '+c.words+(c.missing?' (gone)':'')));
  if(d.db)out.push('Keeps its own database');
  if(d.memory)out.push('Memory: '+d.memory);
  if(P.runs_per_day)out.push('At most '+kCount(P.runs_per_day,'run','runs')+' a day');
  return out;
}
function msStarts(d){return (d.starts||[]).map(s=>s.words.charAt(0).toUpperCase()+s.words.slice(1)+(s.armed?'':', once you turn it on'))}

/* What it does, top to bottom, each part a card you press to read about it */
function msFlow(d){
  const P=MSTUDIO.pick,part=(id,title,lines,o)=>({title,lines:(lines||[]).filter(Boolean),on:()=>msPick(id),selected:P===id,...o});
  const told=(d.told||'').trim(),own=msOwnParts(d);
  return kFlow([
    part('starts','Starts',msStarts(d).slice(0,3)),
    part('told','What it\u2019s told',[told?(told.length>150?told.slice(0,148).replace(/\s\S*$/,'')+'\u2026':told):'Nothing written yet.']),
    part('master','Orchestrator',['Reads that, hands out the work and checks what comes back.',msHolds(d,(d.master||{}).grants)]),
    ...(d.roster||[]).map(m=>part('agent:'+m.name,m.name,[m.missing?'Not on this machine any more.':(m.why||m.about||''),m.linked?'Answers under its own team\u2019s permissions':msHolds(d,m.grants)],
      {side:m.linked||m.missing||typeof avatarSrc!=='function'?null:kFace(avatarSrc(m.name))})),
    part('own','What it uses itself',own.length?own.slice(0,4).concat(own.length>4?['and '+(own.length-4)+' more']:[]):['Nothing of its own. Add a site, a flow, a tool or a run limit here.']),
    part('delivers','Delivers',(d.delivers||[]).map(s=>s.words.charAt(0).toUpperCase()+s.words.slice(1)))]);
}

function msBrain(m){return m.brain&&!/no brain/i.test(m.brain)?'Thinks with '+m.brain:''}
/* one permission as a row: its words, what it was used for, and its switch */
function msGrantRow(d,x){
  const k=((d.usage||{}).by_key||{})[x.key]||{},deny=x.effect==='deny';
  // under its holder's own heading, the holder isn't said again
  const words=(x.say||((deny?'never: ':'')+x.action+' on '+x.resource)).replace(/^(@[\w.@-]+|the mission itself): /,''),said=words.charAt(0).toUpperCase()+words.slice(1);
  const use=deny?'Never allowed':k.used?'Used '+kCount(k.used,'time','times')+', last '+jobAgo(k.last)+(k.refused?'. Refused '+kCount(k.refused,'time','times'):''):k.refused?'Refused '+kCount(k.refused,'time','times'):'Not used yet';
  const r=kRow({title:'',sub:use,meta:[deny?null:kCheck(x.on===false?'Off':'On',x.on!==false,v=>msExecSet(d.name,x.key,v))].filter(Boolean)});
  r.title=x.action+' on '+x.resource+(x.note?'. '+x.note:'');
  r.querySelector('.k-row-t').append(x.link?msLinked(said,x.link):said);
  return r;
}
function msGrantList(d,keys,empty){
  const g=msGrantsOf(d,keys);
  return g.length?kList(g.map(x=>msGrantRow(d,x))):kText(empty||'It holds no permissions of its own.');
}

/* The executor: each permission with who holds it, then what was refused, and what you can add */
function msExecutor(d){
  const u=d.usage||{days:30};
  const secs=[kSec({title:'The mission itself',sub:'What the orchestrator may do.'},msGrantList(d,(d.master||{}).grants,'Nothing of its own: it only hands work to its team.'))];
  (d.roster||[]).forEach(m=>secs.push(m.linked
    ?kSec({title:m.name,sub:'On a linked team. Its team\u2019s own permissions decide; this mission may only ask it.'})
    :kSec({title:m.name,sub:msBrain(m),actions:m.missing?null:[kBtn('Open @'+m.name,()=>msOpen({kind:'agent',name:m.name}),{size:'sm',kind:'quiet'})]},msGrantList(d,m.grants))));
  if((u.refused||[]).length)secs.push(kSec({title:'Refused, not in its executor',sub:'It asked for these and was told no.'},kList(u.refused.map(r=>{
    const row=kRow({lead:kMark('k_alert','#dc2626','sm'),title:r.say||(r.action+' on '+r.resource),sub:kCount(r.times,'time','times')+', last '+jobAgo(r.last)});row.title=r.action+' on '+r.resource;return row}))));
  return kStack(kText('What this mission may use, and what it used in the last '+(u.days||30)+' days. Turn any of it off here.'),
    kSplit('360px',kStack(secs),msAddBox(d)));
}

/* what it has for its own hands: sites, flows, its own tools, other missions, a run limit (flows.set_parts) */
function msAddBox(d){
  const P={sites:[],recordings:[],tools:[],runs_per_day:0,calls:[],...(d.parts||{})};
  ['sites','recordings','tools','calls'].forEach(k=>{P[k]=P[k]||[]});
  const put=(parts,field)=>msExecParts(d.name,parts,field);
  const has=(items,label,del)=>items.map((it,i)=>kRow({title:label(it),meta:[kBtn('Take out',()=>del(i),{size:'sm',kind:'quiet'})]}));
  const sec=(title,sub,rows,...form)=>kSec({title,sub},rows.length?kList(rows):null,...form);
  const MODE={read:'Reads only',ask:'Acts, asks before posting',auto:'Acts and posts on its own'};
  let site='',tool='',runs=P.runs_per_day||0;
  const mode=MSTUDIO.mode||'ask',fSite=kInput({placeholder:'example.com',label:'Site',on:v=>{site=v}}),fTool=kInput({placeholder:'run_python',label:'Tool',on:v=>{tool=v}}),
    fRuns=kInput({type:'number',label:'Runs a day at most',on:v=>{runs=v}});
  fRuns.value=runs;
  const flows=kSelect([{value:'',label:'Pick a flow'}],'',v=>{if(v)put({recordings:[...P.recordings,v]})});
  apiJSON('/api/recordings').then(x=>(x.recordings||[]).map(r=>r.name).filter(n=>n&&!P.recordings.includes(n)).forEach(n=>{const o=kEl('option','',n);o.value=n;flows.append(o)})).catch(()=>{});
  const calls=kSelect([{value:'',label:'Pick one'}],'',v=>{if(v)put({calls:[...P.calls,v]})});
  apiJSON('/api/flows').then(x=>(x.flows||[]).filter(f=>f.name&&f.name!==d.name&&!P.calls.includes(f.name)).forEach(f=>{
    const dept=/-desk$/.test(f.name)&&(f.description||'').split(':')[0].trim(),o=kEl('option','',dept?'The '+dept+' department':f.name);o.value=f.name;calls.append(o)})).catch(()=>{});
  const said={};(d.calls||[]).forEach(c=>{said[c.name]=c.words});
  return kCard({title:'What it uses itself',sub:'Without handing the step to an agent.'},
    sec('Sites it works on','In your signed-in browser.',has(P.sites,s=>s.site+': '+MODE[s.mode||'ask'].toLowerCase(),i=>put({sites:P.sites.filter((_,j)=>j!==i)})),
      fSite,kSelect(Object.keys(MODE).map(k=>({value:k,label:MODE[k]})),mode,v=>{MSTUDIO.mode=v}),
      kBar({},kBtn('Add the site',()=>{if(site.trim())put({sites:[...P.sites,{site:site.trim(),mode:MSTUDIO.mode||'ask'}]},fSite)},{size:'sm'}))),
    sec('Recordings it may replay','Your flows, and what you recorded in the Web window.',has(P.recordings,n=>n,i=>put({recordings:P.recordings.filter((_,j)=>j!==i)})),flows),
    sec('Tools it uses itself','By name, like run_python or mcp:server.',has(P.tools,n=>n,i=>put({tools:P.tools.filter((_,j)=>j!==i)})),
      fTool,kBar({},kBtn('Add the tool',()=>{const v=tool.split(/[\s,]+/).filter(Boolean);if(v.length)put({tools:[...P.tools,...v]},fTool)},{size:'sm'}))),
    sec('Missions and departments it may start','Each runs as its own mission and answers back.',has(P.calls,n=>said[n]||n,i=>put({calls:P.calls.filter((_,j)=>j!==i)})),calls),
    sec('Runs a day at most','0 is no limit.',[],fRuns,
      kBar({},kBtn('Save the limit',()=>put({runs_per_day:Math.max(0,+runs||0)},fRuns),{size:'sm'}))));
}
async function msExecParts(name,parts,field){
  try{await apiJSON('/api/missions/'+encodeURIComponent(name)+'/executor/parts',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(parts)});if(field)kUsed(field);toast('Saved')}
  catch(e){toast(e.message||'could not change it',{kind:'err'})}
  msRepaint();
}
async function msExecSet(name,key,on){
  try{await apiJSON('/api/missions/'+encodeURIComponent(name)+'/executor',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({key,on})});
    toast(on?'Turned on for this mission':'Turned off for this mission')}
  catch(e){toast(e.message||'could not change it',{kind:'err'})}
  msRepaint();
}

/* Runs: what it did, newest first (runlog.history, the same rows as History) */
async function msLoadRuns(name){
  if(MSTUDIO.runs&&MSTUDIO.runs.name===name)return;
  try{const x=await apiJSON('/api/missions/history?mission='+encodeURIComponent(name)+'&limit=40');
    MSTUDIO.runs={name,rows:(x.runs||[]).filter(r=>r.mission===name)}}
  catch(e){MSTUDIO.runs={name,rows:[],error:String(e.message||e)}}
  if(MSTUDIO.sel===name&&MSTUDIO.tab==='runs')msRepaint();
}
function msRunsPane(){
  const R=MSTUDIO.runs;
  if(!R||R.name!==MSTUDIO.sel)return kText('Reading\u2026');
  if(R.error)return kNote(R.error,'err');
  if(!R.rows.length)return kEmpty({icon:'clock',title:'It hasn\u2019t run yet',body:'Run now starts it once, so you can see it work.'});
  return kFlow(R.rows.map(r=>({title:jobHistWhen(r.started_at),sub:[r.started_by,r.seconds?'took '+jobHistTook(Math.round(r.seconds)):''].filter(Boolean).join(', '),
    side:jobHistChip(r.status),lines:r.said?[r.said]:null,state:r.status==='ok'?'done':r.status==='running'?'now':'',on:()=>msPick('run:'+(r.run_id||r.id)),selected:MSTUDIO.pick==='run:'+(r.run_id||r.id)})));
}

/* the part that's picked, or the last run step by step. {title, sub, body:[…]}: the card beside the
   flow and the sheet over it are the same words */
function msPart(d){
  const p=MSTUDIO.pick,edit=t=>kBar({},kBtn(t||'Edit',()=>jobEdit(d.name)));
  if(p==='starts'){
    const more=(d.starts||[]).filter(s=>s.fires).map(s=>s.words+': started it '+kCount(s.fires,'time','times'));
    return {title:'When it starts',sub:'',body:[kLines(msStarts(d)),more.length?kLines(more):null,
      d.hook?kStack(kText('Anything that calls this address starts it. Keep it private.'),kCode(d.hook),kBar({},kBtn('Copy the address',()=>{navigator.clipboard.writeText(d.hook);toast('Copied')},{size:'sm'}))):null,edit('Change when it starts')].filter(Boolean)};
  }
  if(p==='told')return {title:'What it\u2019s told',sub:'The same words, every run.',body:[kWords(d.told||'Nothing written yet.'),edit('Change it')]};
  if(p==='master'){
    const lim=d.limits||{},o=d.own||{};
    return {title:'Orchestrator',sub:(d.master||{}).name,body:[
      kLines(['At most '+(lim.steps||'?')+' steps, '+(lim.hand_overs||'?')+' hand-overs and '+(Math.round((lim.seconds||0)/60)||'?')+' minutes a run.',
        lim.autonomy?'Autonomy: at most '+lim.autonomy+'.':'',o.runs_per_day?'Today: '+(o.runs_today||0)+' of the '+kCount(o.runs_per_day,'run','runs')+' it may have.':'']),
      msGrantList(d,(d.master||{}).grants,'Nothing of its own: it only hands work to its team.')]};
  }
  if(p.startsWith('agent:')){
    const m=(d.roster||[]).find(x=>'agent:'+x.name===p)||{};
    return {title:m.name||'',sub:m.linked?'On a linked team':msBrain(m),body:[
      m.missing?kNote('This agent isn\u2019t on this machine any more. The mission hands it nothing until you add it back or change the team in Edit.','warn'):null,
      kLines([m.why,m.about&&m.about!==m.why?m.about:'']),
      kText('What it may use on this mission',true),
      m.linked?kText('Its own team\u2019s permissions decide. This mission may only ask it.'):msGrantList(d,m.grants),
      m.name&&!m.missing&&!m.linked?kBar({},kBtn('Open @'+m.name,()=>msOpen({kind:'agent',name:m.name}))):null].filter(Boolean)};
  }
  if(p==='own')return {title:'What it uses itself',sub:'',body:[kLines(msOwnParts(d).length?msOwnParts(d):['Nothing yet.']),
    kBar({},kBtn('Add to it',()=>{MSTUDIO.pick='';MSTUDIO.tab='exec';if(MSTUDIO.sheet)MSTUDIO.sheet.close();else msRepaint()}))]};
  if(p==='delivers')return {title:'Where results go',sub:'',body:[kLines((d.delivers||[]).map(s=>s.words)),edit('Change it')]};
  if(p.startsWith('run:')){
    const id=p.slice(4),r=((MSTUDIO.runs||{}).rows||[]).find(x=>(x.run_id||x.id)===id)||{};
    return {title:'This run',sub:jobHistFacts(r),body:[r.said?kWords(r.said):null,kBar({},jobHistDoors(r)),
      d.last&&r.run_id&&d.last.run_id===r.run_id?msRunSteps(d,d.last):null].filter(Boolean)};
  }
  if(!d.last)return {title:'Not run yet',sub:'Press any part to see what it may do.',body:[kText('Give it one run now, so you can see it work.'),msRunWith(d)]};
  const st=(d.last.status||'')==='ok'?'done':d.last.status==='parked'?'waiting for you':d.last.status||'?';
  return {title:'Last run: '+st,sub:jobAgo(d.last.started)+(d.last.tokens?', '+d.last.tokens.toLocaleString()+' tokens':''),body:[msRunSteps(d,d.last),msRunWith(d)].filter(Boolean)};
}
function msInspector(d){
  const x=msPart(d);
  const c=kCard({title:x.title,sub:x.sub,side:MSTUDIO.pick?kBtn('Close',()=>msPick(MSTUDIO.pick),{size:'sm',kind:'quiet'}):null},...x.body);
  c.setAttribute('aria-live','polite');return c;
}
function msRunSteps(d,l){
  const s=(l.steps||[]).map(x=>{const agent=(d.roster||[]).some(m=>m.name===x.who&&!m.missing&&!m.linked),t=kEl('div');
    if(x.who)t.append(agent?msLinkBtn(x.who,{kind:'agent',name:x.who}):x.who,' ');
    t.append(document.createTextNode(x.text));return t});
  return s.length?kLines(s.concat(l.more?['and '+l.more+' more steps']:[])):null;
}
/* one run with something of yours to work on (POST /api/flows/{name}/run {input}) */
function msRunWith(d){
  if((JOBS.installed.find(x=>x.name===d.name)||{}).kind==='desk')return null;
  let say='';
  const go=async()=>{
    if(!say.trim())return jobRunNow(d.name);
    try{const r=await apiJSON('/api/flows/'+encodeURIComponent(d.name)+'/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({input:say.trim(),surface:'gui'})});
      toast('\u25b6 '+d.name+' started');if(typeof fgWatch==='function')fgWatch(r.run_id)}
    catch(e){toast(e.message,{kind:'err'})}};
  return kStack(kField('Something for this run (optional)',kInput({placeholder:'Look at the Pro plan too',on:v=>{say=v},enter:go})),kBar({},kBtn('Run it with that',go,{size:'sm'})));
}
/* the end of the page: taking a mission away */
async function msDelete(d){
  if(d.draft&&!d.enabled)await discardFlow(d.name);else await delFlow(d.name);
  await jobsLoad();if(!JOBS.installed.some(j=>j.name===d.name)){MSTUDIO.sel='';jobGo('list')}
}
