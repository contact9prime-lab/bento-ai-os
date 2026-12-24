/* ================= A mission that works on a goal by itself =================
   pursuit.py and pursuitrun.py, /api/pursuits; `bento mission` in a terminal. Design:
   docs/design/missions-that-work-by-themselves.md. What it is for, how it stands, what waits for you,
   what it just did, is doing and does next, what it believes, and everything it decided with why.

   It lives in Missions (JOBS.view 'pursuit'), because it is a mission: its team, its permissions and
   its runs are one tap away in the Mission Studio (14d). Setting one up is the first thing on New
   mission: say the goal, read what it would do, change anything, Start.

   Built from the kit: text nodes only, because the goal, its steps and its beliefs are a model's or a
   person's words. GUI and phone: this. SUI: identical. TUI: `bento mission`. State is `var`. */
var PURSUIT={d:null,sel:'',one:null,tab:'did',said:'',draft:null,drafting:false,err:'',busy:false,seen:''};

async function pursuitApi(path,method,body){
  return apiJSON('/api/pursuits'+(path||''),method?{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})}:undefined);
}
async function pursuitLoad(){try{PURSUIT.d=await pursuitApi()}catch(e){PURSUIT.d=PURSUIT.d||{pursuits:[]}}return PURSUIT.d}
function pursuitOf(flow){return ((PURSUIT.d||{}).pursuits||[]).find(p=>p.flow===flow)}
/* open its page, from anywhere that names it: Home, the Brief, a notice, the Missions list */
function pursuitOpen(id){
  if(PURSUIT.sel!==id){PURSUIT.one=null;PURSUIT.tab='did'}
  PURSUIT.sel=id;PURSUIT.seen='';JOBS.tab='run';JOBS.view='pursuit';JOBS.pick='';JOBS.want=null;JOBS.aiDraft=null;
  winRoom(openApp('jobs'),1240);refreshApp('jobs');
}
/* the set-up screen with a goal already in it: a company's own, one kept in Goals, or none */
function pursuitNew(said,extra){
  Object.assign(PURSUIT,{said:said||'',draft:null,err:'',extra:extra||null});
  JOBS.tab='run';JOBS.view='new';JOBS.pick='';JOBS.want=null;JOBS.aiDraft=null;
  winRoom(openApp('jobs'),1100);refreshApp('jobs');
  if(said)pursuitDraft();
}

/* ---- in the list ---- */
var PURSUIT_TONE={'ahead':'ok','on track':'ok','reached':'ok','there':'ok','a little behind':'warn','behind':'warn','out of reach at this pace':'err'};
function pursuitChip(p){
  if(p.state!=='active')return kChip({paused:'Paused',reached:'Reached',ended:'Ended'}[p.state]||p.state,p.state==='reached'?'ok':'');
  if((p.waiting||[]).length)return kChip('Waiting for you','warn');
  const s=p.standing.state;return ['none','going'].includes(s)?kChip('Working','ok'):kChip(s.charAt(0).toUpperCase()+s.slice(1),PURSUIT_TONE[s]||'');
}
function pursuitCard(p){
  const now=p.doing||{};
  const c=kCard({on:()=>pursuitOpen(p.id),mark:{icon:'k_flag',tint:JOB_TINT},title:p.title,sub:p.company||(p.due?'By '+pursuitDay(p.due):'Your own agents'),label:'Open '+p.title,
    foot:[pursuitChip(p)]},p.standing.frac!=null?kMeter(p.standing.frac,p.standing.words):kText(p.say),
    p.state==='active'&&now.title?kText(now.title==='Sleeping'&&p.next?p.next.title+'.':'Now: '+now.title):null);
  c.dataset.pursuit=p.id;return c;
}
function pursuitList(){
  const rows=(PURSUIT.d||{}).pursuits||[],of=(PURSUIT.d||{}).offer;
  if(!rows.length&&!of)return null;
  return kSec({title:'Working on a goal',sub:'Each one decides its own next step, sleeps and wakes, and asks you before anything goes out.'},
    of?pursuitOffer(of):null,rows.length?kGrid(300,...rows.map(pursuitCard)):null);
}
function pursuitOffer(of){
  const c=kCard({mark:{icon:'k_flag',tint:'var(--acc)'},title:'Let '+of.name+' work on what it\u2019s for',sub:of.objective},
    kBar({},kBtn('Set it up',()=>pursuitNew(of.objective,{company:of.name}),{kind:'primary'})));
  c.dataset.pursuit='offer';return c;
}

/* ---- setting one up ---- */
function pursuitDay(d){try{return new Date(d+'T12:00').toLocaleDateString(undefined,{day:'numeric',month:'long',year:new Date(d).getFullYear()===new Date().getFullYear()?undefined:'numeric'})}catch(e){return d}}
function pursuitAskBox(){
  if(PURSUIT.draft)return pursuitForm(PURSUIT.draft);
  const box=kInput({rows:3,max:1500,value:PURSUIT.said,label:'The goal',placeholder:'Fill my Thursday pottery class: 40 students by the end of February',on:v=>{PURSUIT.said=v}});
  box.onkeydown=e=>{if(e.key==='Enter'&&(e.metaKey||e.ctrlKey))pursuitDraft()};
  const go=kBtn(PURSUIT.drafting?'Working it out\u2026':'Set it up',pursuitDraft,{kind:'primary',icon:'sparkles',disabled:PURSUIT.drafting});go.dataset.pursuit='draft';
  return kSec({title:'A goal to work on',sub:'Say what you want to reach. Bento works on it day after day until it\u2019s there.'},
    kCard({},box,PURSUIT.err?kNote(PURSUIT.err,'err'):null,kBar({},go,PURSUIT.drafting?kText('It works out how to count it and what it may need.'):null)));
}
async function pursuitDraft(){
  const said=(PURSUIT.said||'').trim();if(said.length<4)return toast('Say what you want to reach',{kind:'warn'});
  if(PURSUIT.drafting)return;
  PURSUIT.drafting=true;PURSUIT.err='';refreshApp('jobs');
  try{PURSUIT.draft=await pursuitApi('/draft','POST',{text:said,...(PURSUIT.extra||{})})}catch(e){PURSUIT.err=e.message||String(e)}
  PURSUIT.drafting=false;refreshApp('jobs');
}
var PURSUIT_ASKS={money:'Spend or trade money',post:'Post in public',message:'Message people',device:'Switch things in the room',outside:'Change something in a connected service'};
/* The draft lives in PURSUIT.draft and every field writes into it: the page is drawn again under
   whoever is filling it in. */
function pursuitForm(d){
  const set=k=>v=>{d[k]=v},n=k=>v=>{d[k]=v===''?null:+v},lim=k=>v=>{d.limits[k]=+v||0};
  const go=kBtn('Start',async()=>{
    if(PURSUIT.busy)return;PURSUIT.busy=true;go.disabled=true;
    try{const r=await pursuitApi('','POST',{...d,company:d.company||'none'});Object.assign(PURSUIT,{draft:null,said:'',extra:null});await pursuitLoad();
      toast('\u2713 Started. It\u2019s getting ready now.');pursuitOpen(r.pursuit.id)}
    catch(e){why.replaceChildren(kNote(e.message||String(e),'err'))}
    finally{PURSUIT.busy=false;go.disabled=false}
  },{kind:'primary',icon:'check'}),why=kStack();
  go.dataset.pursuit='start';
  const left=kSec({title:'The goal'},kCard({},
    kField('What you want',kInput({value:d.title,max:90,on:set('title')})),
    kField('Reached when',kInput({value:d.target,max:200,on:set('target')})),
    kField('How it\u2019s counted',kInput({rows:2,value:d.measure,max:200,placeholder:'Names on the class list, read from the sheet',on:set('measure')}),'And where the number comes from, so it can look for itself.'),
    kGrid(120,kField('Now',kInput({type:'number',value:d.from_n,on:n('from_n')})),kField('To reach',kInput({type:'number',value:d.to_n,on:n('to_n')})),
      kField('Of what',kInput({value:d.unit,max:24,placeholder:'students',on:set('unit')})),kField('By',kInput({type:'date',value:d.due,on:set('due')})))),
    d.unread?kNote('Bento couldn\u2019t work out the details, so they\u2019re yours to fill in.','warn'):null);
  const right=kSec({title:'What you\u2019re agreeing to',sub:'Change any of this later. Pause stops it at once.'},kCard({sunk:true},
    kText('It asks you every time before it would:',true),kLines(((d.risk_words||[]).length?d.risk_words.map(r=>PURSUIT_ASKS[r.id]||r.words):['Send, post, buy or change anything outside this computer'])),
    kText('Without asking it may:',true),kLines(d.may||[]),
    d.company?kText('They work at '+d.company+'.'):null),
    kCard({},kText('Limits, a day',true),kGrid(130,
      kField('Looks',kInput({type:'number',value:d.limits.looks_day,on:lim('looks_day')}),'How often it wakes up'),
      kField('Posts and messages',kInput({type:'number',value:d.limits.sends_day,on:lim('sends_day')}),'Each is still asked'),
      kField('AI tokens',kInput({type:'number',value:d.limits.tokens_day,on:lim('tokens_day')}),'Then it sleeps until tomorrow'))));
  return kStack(kHead({back:{label:'Say it another way',on:()=>{PURSUIT.draft=null;refreshApp('jobs')}},title:'Ready when you are',sub:d.first?'First it would: '+d.first:'It gets ready first, then picks its first step.',mark:{icon:'k_flag'},tint:JOB_TINT}),
    kSplit('1fr',left,right),why,kBar({},go,kBtn('Not now',()=>{Object.assign(PURSUIT,{draft:null,said:'',extra:null});jobGo('list')},{kind:'quiet'})));
}

/* ---- its page ---- */
async function pursuitRender(body,w){
  const id=PURSUIT.sel;let d;
  try{d=await pursuitApi('/'+encodeURIComponent(id))}
  catch(e){jobPaint(body,kHead({back:{label:'Your missions',on:()=>jobGo('list')},title:'Not here'}),kNote(e.message||String(e),'warn'));return}
  if(PURSUIT.sel!==id||JOBS.view!=='pursuit'||JOBS.tab!=='run')return;
  // what's new since last time is read once, then marked as seen: it stays on screen while this page is open
  if(PURSUIT.seen!==id){PURSUIT.seen=id;PURSUIT.since=d.since;pursuitApi('/'+encodeURIComponent(id)+'/seen','POST',{}).catch(()=>{})}
  d.since=PURSUIT.since;PURSUIT.one=d;
  jobPaint(body,pursuitPage(d));
  // a step in progress says more every few seconds; otherwise a change arrives by itself (09c-live.js)
  if(w)winTick(w,()=>{if(JOBS.view==='pursuit'&&JOBS.tab==='run'&&PURSUIT.one&&PURSUIT.one.state==='active')pursuitAgain(body)},PURSUIT.one.doing&&(PURSUIT.one.doing.run_id||!PURSUIT.one.doing.sub)?5000:30000,{key:'pursuit',now:false});
}
async function pursuitAgain(body){
  const id=PURSUIT.sel;
  try{const d=await pursuitApi('/'+encodeURIComponent(id));if(id!==PURSUIT.sel||JOBS.view!=='pursuit')return;
    d.since=PURSUIT.since;const {at,...a}=d,{at:_,...b}=PURSUIT.one||{};if(JSON.stringify(a)===JSON.stringify(b))return;PURSUIT.one=d;jobPaint(body,pursuitPage(d))}catch(e){}
}
async function pursuitDo(action,text,said){
  try{const d=await pursuitApi('/'+encodeURIComponent(PURSUIT.sel)+'/do','POST',{action,text});if(said)toast(said);PURSUIT.one=d;await pursuitLoad();refreshApp('jobs');return d}
  catch(e){toast(e.message||String(e),{kind:'err'});return null}
}
function pursuitPage(d){
  const on=d.state==='active';
  const acts=[on?kBtn('Wake it now',()=>pursuitDo('wake','','It\u2019s looking now.')):null,
    d.state==='paused'?kBtn('Carry on',()=>pursuitDo('resume','','\u2713 Working again.'),{kind:'primary'}):on?kBtn('Pause',()=>pursuitDo('pause','','Paused. It does nothing until you say carry on.')):null].filter(Boolean);
  const main=kStack(
    kHead({back:{label:'Your missions',on:()=>jobGo('list')},eyebrow:[d.title,d.company].filter(Boolean).join(' \u00b7 '),title:d.say||d.title,say:true,
      sub:d.since?'Since you last looked: '+d.since+'.':'',actions:acts}),
    ...(d.waiting||[]).map(pursuitWaiting),
    d.end_why&&!on?kNote(d.end_why,d.state==='reached'?'ok':''):null,
    pursuitCourse(d),
    kGrid(220,d.did?kCard({eyebrow:'Just did',title:d.did.title,body:d.did.sub},pursuitFile(d.did)):kCard({eyebrow:'Just did',title:'Nothing yet',body:'It has only started.'}),
      kCard({eyebrow:on?'Doing now':'Now',title:d.doing.title,body:d.doing.sub,selected:!!d.doing.run_id}),
      d.next?kCard({eyebrow:'Next',title:d.next.title,body:d.next.sub}):null),
    kTabs([{id:'did',label:'What it has done'},{id:'plan',label:'The goal and limits'}],PURSUIT.tab,t=>{PURSUIT.tab=t;refreshApp('jobs')}),
    PURSUIT.tab==='plan'?pursuitPlan(d):pursuitDid(d));
  return kAside(main,pursuitSide(d),340);
}
/* What waits for you: the exact thing, readable in full, and the two answers. */
function pursuitWaiting(a){
  const say=async(yes,text)=>{
    if(PURSUIT.busy)return;PURSUIT.busy=true;
    try{PURSUIT.one=await pursuitApi('/asks/'+encodeURIComponent(a.id),'POST',{yes,text});toast(yes===false?'Noted. It works around that.':a.kind==='action'?'\u2713 Doing it now.':'\u2713 Noted.');
      if(typeof briefLoad==='function')briefLoad();await pursuitLoad();refreshApp('jobs')}
    catch(e){toast(e.message||String(e),{kind:'err'});refreshApp('jobs')}finally{PURSUIT.busy=false}};
  let c;
  if(a.kind==='question'){
    const i=kInput({label:'Your answer',placeholder:'Your answer',enter:v=>{if(v.trim()){kUsed(i);say(true,v.trim())}}});
    c=kAsk({title:a.title,sub:a.sub},[i,kBtn('Answer',()=>{if(!i.value.trim())return i.focus();const v=i.value.trim();kUsed(i);say(true,v)},{kind:'primary'}),kBtn('I\u2019d rather not say',()=>say(false),{kind:'quiet'})]);
  }else{
    const w={action:['Yes, do it','No'],finish:['Yes, it\u2019s reached','Not yet'],unsure:['Yes, it happened','No, it didn\u2019t']}[a.kind]||['Yes','No'];
    const yes=kBtn(w[0],()=>say(true),{kind:'primary'});yes.dataset.ask='yes';
    c=kAsk({title:a.title,sub:a.sub},[a.body?kBtn('Read it',()=>{const sh=kSheet({title:a.title,sub:'Exactly what goes out if you say yes.',actions:[kBtn(w[1],()=>{sh.close();say(false)}),kBtn(w[0],()=>{sh.close();say(true)},{kind:'primary'})]},kWords(a.body,true))}):null,kBtn(w[1],()=>say(false)),yes]);
  }
  c.dataset.ask=a.id;return c;
}
/* what a step made, kept as a file by Bento: read here, on a phone too */
function pursuitFile(s){
  if(!s||!s.file)return null;
  return kBtn('Read what it made',async()=>{
    let t='';try{const r=await fetch(fileGetURL(s.file));if(!r.ok)throw 0;t=(await r.text()).replace(/^# .*\n+/,'')}catch(e){return toast('That file can\u2019t be read. It may have been moved.',{kind:'err'})}
    kSheet({title:s.title,sub:s.file.split('/').slice(-3).join('/'),wide:true,actions:[kBtn('Download',()=>fileDownload(s.file))]},kWords(t,true))},{kind:'quiet',size:'s'});
}
function pursuitCourse(d){
  if(d.now_n==null&&d.to_n==null)return null;
  const s=d.standing,r=x=>Math.round(x*10)/10;
  return kCourse({n:d.now_n,unit:d.unit,to:d.to_n,from:d.from_n,start:d.created_at,now:d.at,points:d.points,band:d.course||[],end:d.due?pursuitDay(d.due):'',
    words:[d.now_n==null?'Not counted yet.':(d.unit||'')+' now.'+(s.low!=null?' Expected '+(r(s.low)===r(s.high)?r(s.low):Math.floor(s.low)+' to '+Math.ceil(s.high))+' by today.':''),[d.now_src,d.now_ago].filter(Boolean).join(', ')]});
}
/* Every line it kept, newest first. One that was a decision opens: why, what it expected, what
   happened, and what it chose not to do. */
function pursuitDid(d){
  const rows=(d.log||[]).map(x=>{
    const more=[x.why?'Why: '+x.why:'',x.expect?'It expected: '+x.expect:'',x.happened?'What happened: '+x.happened:'',
      ...(x.dropped||[]).map(o=>'Not chosen: '+o.title+(o.why?'. '+o.why:''))].filter(Boolean);
    return {when:x.when,text:x.text+(x.times?' '+x.times+' times running.':''),tone:x.kind==='you'?'you':'',more,act:x.kind==='result'?pursuitFile({title:x.text,file:x.file}):null}});
  return rows.length?kLog(rows):kText('Nothing yet. It writes down each thing it decides, and why.');
}
function pursuitPlan(d){
  const v={},lim={...d.limits},num=k=>x=>{lim[k]=+x||0;v.limits=lim};
  const save=kBtn('Save',async()=>{if(!Object.keys(v).length)return toast('Nothing has changed');
    try{PURSUIT.one=await pursuitApi('/'+encodeURIComponent(d.id),'PUT',v);toast('\u2713 Saved. It takes this into account now.');refreshApp('jobs')}catch(e){toast(e.message||String(e),{kind:'err'})}},{kind:'primary'});
  const u=d.used||{};
  return kStack(
    kCard({},kField('Reached when',kInput({value:d.target,max:200,on:x=>{v.target=x}})),kField('How it\u2019s counted',kInput({value:d.measure,max:200,on:x=>{v.measure=x}})),
      kGrid(150,kField('To reach',kInput({type:'number',value:d.to_n,on:x=>{v.to_n=x===''?null:+x}})),kField('By',kInput({type:'date',value:d.due,on:x=>{v.due=x}})))),
    kCard({title:'Limits, a day',sub:'Only you can change these.'},kGrid(150,
      kField('Looks',kInput({type:'number',value:lim.looks_day,on:num('looks_day')}),u.looks+' today'),
      kField('Posts and messages',kInput({type:'number',value:lim.sends_day,on:num('sends_day')}),u.sends+' today'),
      kField('AI tokens',kInput({type:'number',value:lim.tokens_day,on:num('tokens_day')}),Number(u.tokens||0).toLocaleString()+' today'),
      kField('Minutes between looks',kInput({type:'number',value:lim.gap_min,on:num('gap_min')}),'Works '+d.hours_words))),
    kBar({},save,kBtn('Its team, permissions and runs',()=>jobStudio(d.flow,true)),
      d.state==='active'||d.state==='paused'?kBtn('It\u2019s reached',()=>pursuitDo('reached','','\u2713 Reached. Well done.'),{kind:'quiet'}):null,
      d.state==='active'||d.state==='paused'?kBtn('End it',async()=>{if(await osConfirm('End \u201c'+d.title+'\u201d?','It stops for good. What it did and learned stays here.'))pursuitDo('end','','Ended.')},{kind:'quiet'}):null,
      kBtn('Delete',async()=>{if(!await osConfirm('Delete \u201c'+d.title+'\u201d?','What it did and learned goes too. Pause keeps it.',{danger:true,confirmText:'Delete'}))return;
        try{await pursuitApi('/'+encodeURIComponent(d.id),'DELETE');toast('\u2713 Deleted');await pursuitLoad();jobGo('list')}catch(e){toast(e.message,{kind:'err'})}},{kind:'danger',icon:'k_trash'})));
}
function pursuitSide(d){
  const tell=()=>{const t=i.value.trim();if(!t)return i.focus();kUsed(i);i.value='';pursuitDo('say',t,'\u2713 It hears that at its next look, which is now.')};
  const i=kInput({label:'Tell it something',placeholder:'Tell it something',max:600,enter:tell});
  return kSec({title:'What it believes'},
    (d.beliefs||[]).length?kStack(...d.beliefs.map(b=>{const you=b.source==='you';return kCard({title:b.text,foot:[kChip(b.label,you?'acc':'')]},
      you?kText('You told it this.'):kMeter(b.sure/100,b.evidence||'Nothing behind it yet.'))})):kCard({sunk:true},kText('Nothing yet. What it thinks will work, and how sure it is, shows here.')),
    d.state==='active'||d.state==='paused'?kBar({},i,kBtn('Send',tell,{kind:'primary'})):null);
}
