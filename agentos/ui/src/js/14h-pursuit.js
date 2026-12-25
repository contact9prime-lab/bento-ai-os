/* ================= A mission that works on a goal by itself =================
   pursuit.py and pursuitrun.py, /api/pursuits; `bento mission` in a terminal. Design:
   docs/design/missions-that-work-by-themselves.md. What it is for, how it stands, what waits for you,
   what it just did, is doing and does next, what it studied, what it believes, and everything it decided
   with why. All of it can be steered from here: correct a belief, choose or drop the next step, stop the one
   in hand, write to it while it works, send it another way (it says back what it understood first), or take
   it back to a way it worked before.

   It lives in Missions (JOBS.view 'pursuit'), because it is a mission: its team, its permissions and
   its runs are one tap away in the Mission Studio (14d). Setting one up is the first thing on New
   mission: say the goal, read what it would do, change anything, Start.

   Built from the kit: text nodes only, because the goal, its steps and its beliefs are a model's or a
   person's words. GUI and phone: this. SUI: identical. TUI: `bento mission`. State is `var`. */
var PURSUIT={d:null,sel:'',one:null,asks:'',tab:'',show:'',shown:null,said:'',draft:null,drafting:false,err:'',busy:false,seen:''};

async function pursuitApi(path,method,body){
  return apiJSON('/api/pursuits'+(path||''),method?{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})}:undefined);
}
async function pursuitLoad(){try{PURSUIT.d=await pursuitApi()}catch(e){PURSUIT.d=PURSUIT.d||{pursuits:[]}}return PURSUIT.d}
function pursuitOf(flow){return ((PURSUIT.d||{}).pursuits||[]).find(p=>p.flow===flow)}
/* open its page, from anywhere that names it: Home, the Brief, a notice, the Missions list */
function pursuitOpen(id){
  if(PURSUIT.sel!==id)Object.assign(PURSUIT,{one:null,tab:'',show:'',shown:null})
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
function pursuitPic(p){return gbPic(p.goal&&p.goal.tied?'goal:'+p.goal.id:'mission:'+p.id)}
function pursuitCard(p){
  const now=p.doing||{};
  const c=kCard({on:()=>pursuitOpen(p.id),pic:pursuitPic(p),title:p.title,sub:p.company||(p.due?'By '+pursuitDay(p.due):'Your own agents'),label:'Open '+p.title,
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
    (d.risk_words||[]).some(r=>r.id==='money')?kCheck('Practise first. Orders are written down and nothing is spent.',d.paper!==false,x=>{d.paper=x}):null,
    kText('Without asking it may:',true),kLines(d.may||[]),
    d.company?kText('They work at '+d.company+'.'):null,
    (d.connected||[]).length?kText('Connected services it may use:',true):null,
    ...(d.connected||[]).map(n=>kCheck(n+'. It can look by itself; changing something asks.',(d.services||[]).includes(n),x=>{d.services=(d.services||[]).filter(y=>y!==n).concat(x?[n]:[])}))),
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
  let n=0;
  if(w)winTick(w,()=>{const o=PURSUIT.one;if(JOBS.view!=='pursuit'||JOBS.tab!=='run'||!o)return;
    const busy=o.reading||o.state==='active'&&(o.doing.run_id||!o.doing.sub||!(o.approaches||[]).length);   // reading a change, working, or still studying
    if(busy||++n%10===0)pursuitAgain(body)},3000,{key:'pursuit',now:false});
}
async function pursuitAgain(body){
  const id=PURSUIT.sel;
  try{const d=await pursuitApi('/'+encodeURIComponent(id));if(id!==PURSUIT.sel||JOBS.view!=='pursuit')return;
    d.since=PURSUIT.since;const {at,...a}=d,{at:_,...b}=PURSUIT.one||{};if(JSON.stringify(a)===JSON.stringify(b))return;PURSUIT.one=d;jobPaint(body,pursuitPage(d))}catch(e){}
}
/* its page, and its goal's when that one is open, drawn again after something changed */
async function pursuitDrawn(d){
  if(d&&d.id===PURSUIT.sel)PURSUIT.one=d;
  await pursuitLoad();if(winsOf('jobs').length)refreshApp('jobs');
  if(typeof goalWin==='function'&&goalWin()&&GOALS.view==='one')await goalLoad();
}
/* `pid` is another mission than the one on this page: the one on a goal's */
async function pursuitDo(action,text,said,more,pid){
  try{const d=await pursuitApi('/'+encodeURIComponent(pid||PURSUIT.sel)+'/do','POST',{action,text,...(more||{})});if(said)toast(said);await pursuitDrawn(d);return d}
  catch(e){toast(e.message||String(e),{kind:'err'});return null}
}
function pursuitPage(d){
  const on=d.state==='active',open=on||d.state==='paused',getting=open&&!(d.approaches||[]).length;
  const tab=PURSUIT.tab||(getting?'study':'did'),st=d.study||{questions:[]};
  const acts=[kBtn('See it BIG',()=>bigMission(d.id),{icon:'sparkles'}),on?kBtn('Wake it now',()=>pursuitDo('wake','','It\u2019s looking now.')):null,
    d.state==='paused'?kBtn('Carry on',()=>pursuitDo('resume','','\u2713 Working again.'),{kind:'primary'}):on?kBtn('Pause',()=>pursuitDo('pause','','Paused. It does nothing until you say carry on.')):null].filter(Boolean);
  const main=kStack(
    kHead({back:{label:'Your missions',on:()=>jobGo('list')},eyebrow:[d.title,d.company].filter(Boolean).join(' \u00b7 '),title:d.say||d.title,say:true,pic:gbPic(d.goal&&d.goal.tied?'goal:'+d.goal.id:'mission:'+d.id),
      sub:d.since?'Since you last looked: '+d.since+'.':'',actions:acts}),
    d.goal?d.goal.tied?kBar({},kBtn('Its goal: '+d.goal.title,()=>goalOpen(d.goal.id),{kind:'quiet',size:'sm',icon:'k_target'})):
      kAsk({title:'Is this for your goal \u201c'+d.goal.title+'\u201d?',sub:'It would work from that plan and tick its steps there.'},[kBtn('Yes, tie them',()=>goalTie(d.goal.id,d.id),{kind:'primary'})]):null,
    d.reach&&!(d.waiting||[]).some(a=>(a.sub||'').includes(d.reach.slice(0,80)))?kNote('This looks out of reach. '+d.reach,'warn'):null,   // its question says it already
    d.paper?kBar({},kNote('On paper. Orders are written down and nothing is spent. '+d.paper_words),!d.ready?null:kBtn('Use real money',async()=>{if(await osConfirm('Use real money?','Each order asks you first, until you allow a kind. Practice results stay marked as practice.',{confirmText:'Use real money'}))pursuitDo('real','','\u2713 It uses real money from now on. Each order asks you.')},{size:'sm'})):null,
    d.reading?kNote('It\u2019s reading what you asked it to change. It says back what it understood in a moment.'):null,
    ...pursuitAsks(d),
    d.end_why&&!on?kNote(d.end_why,d.state==='reached'?'ok':''):null,
    kLoop(d.loop||[],pursuitPart),
    pursuitCourse(d),
    getting?null:kGrid(220,d.did?kCard({eyebrow:'Just did',title:d.did.title,body:d.did.sub},pursuitFile(d.did)):kCard({eyebrow:'Just did',title:st.done?'It studied':'It made its plan',body:st.done?st.done+' of '+st.all+' questions answered.':''}),
      kCard({eyebrow:on?'Doing now':'Now',title:d.doing.title,body:d.doing.sub,selected:!!d.doing.run_id},d.doing.id?kBar({},pursuitStop(d.doing.title)):null),
      d.next?kCard({eyebrow:d.next.yours?'Next, chosen by you':'Next',title:d.next.title,body:d.next.sub},pursuitNextActs(d)):null),
    pursuitLive(d),
    kTabs([{id:'did',label:'What it did'},{id:'study',label:'What it studied',n:st.all||null},{id:'plan',label:'Goal and ways'}],tab,pursuitTab),
    tab==='plan'?pursuitPlan(d):tab==='study'?pursuitStudy(d):pursuitDid(d));
  return kAside(main,pursuitSide(d,open),340);
}
function pursuitTab(t){PURSUIT.tab=t;refreshApp('jobs')}
/* a part of the loop opens where what it did there is kept */
function pursuitPart(id){
  const to={goal:'plan',measure:'plan',limits:'plan',prepare:'study'}[id]||'did';
  PURSUIT.tab=to;if(to==='did')pursuitShow({next:'decisions',act:'results',judge:'results'}[id]||'');else refreshApp('jobs');
  setTimeout(()=>{const t=document.querySelector('.win .k-tabs');if(t)t.scrollIntoView({block:'start',behavior:'smooth'})},350);
}
function pursuitStop(title){
  return kBtn('Stop this step',async()=>{if(await osConfirm('Stop \u201c'+title+'\u201d?','What it had prepared to send for it is dropped too. It decides on something else now.',{confirmText:'Stop it'}))pursuitDo('skip','','Stopped. It\u2019s deciding again.')},{size:'sm'});
}
function pursuitNextActs(d){
  return kBar({},d.next.can&&d.next.at?kBtn('Do it now',()=>pursuitDo(d.next.yours?'wake':'next-now',d.next.title,'It\u2019s on it.'),{size:'sm'}):null,
    kBtn(d.next.can?'Change it':'Choose it',()=>pursuitNextSheet(d),{size:'sm'}),
    d.next.can&&!d.doing.id?kBtn('Not this',()=>pursuitDo('skip','','Dropped. It\u2019s deciding again.'),{kind:'quiet',size:'sm'}):null);
}
function pursuitNextSheet(d){
  const i=kInput({rows:3,max:500,value:d.next.yours?d.next.title:'',label:'The next step',placeholder:'Ask the ten who came in March whether they\u2019d come again'});
  const go=now=>{const t=i.value.trim();if(!t)return i.focus();sh.close();pursuitDo(now?'next-now':'next',t,now?'It\u2019s on it.':'\u2713 That\u2019s its next step.')};
  const sh=kSheet({title:'What should it do next?',sub:'It does this whatever it had in mind. Anything that leaves this computer still asks you.',
    actions:[kBtn('At its next look',()=>go(false)),kBtn('Do it now',()=>go(true),{kind:'primary'})]},kField('The next step',i));
}
/* Who is doing what in the step in hand, with which tool, and what came back. Asleep: what wakes it. */
function pursuitLive(d){
  if((d.live||[]).length)return kSec({title:'This minute'},kList(d.live.map(x=>kRow({lead:kMark(x.going?'refresh':x.ok?'check':'k_alert',x.going?'var(--acc)':x.ok?'var(--ok)':'var(--warn)','sm'),
    title:x.who+': '+x.what,sub:[x.detail,x.came?'\u2192 '+x.came:x.going?'Working\u2026':''].filter(Boolean).join(' '),meta:[x.when]}))));
  return (d.wakes||[]).length?kFold('What wakes it',{},kLines(d.wakes)):null;
}
/* A change of direction, said back before anything changes. */
function pursuitTurn(a){
  const t=a.turn||{},mine=t.by==='you';
  const say=async yes=>{if(PURSUIT.busy)return;PURSUIT.busy=true;
    try{const d=await pursuitApi('/asks/'+encodeURIComponent(a.id),'POST',{yes});toast(yes?'\u2713 It goes that way from now on.':'It carries on as it was.');
      if(typeof briefLoad==='function')briefLoad();await pursuitDrawn(d)}
    catch(e){toast(e.message||String(e),{kind:'err'});refreshApp('jobs')}finally{PURSUIT.busy=false}};
  const part=(name,rows)=>rows.length?kStack(kText(name,true),kLines(rows)):null;
  const yes=kBtn('Yes, go that way',()=>say(true),{kind:'primary',icon:'check'});yes.dataset.ask='yes';
  const c=kCard({selected:true,eyebrow:mine?'Before it changes direction':'It wants to change direction',title:t.understood||a.title,
      sub:t.unread?'Bento couldn\u2019t work out the details, so these are your own words.':mine?'This is what it understood. Nothing changes until you say yes.':'It carries on as it is until you answer.'},
    kGrid(200,part('It stops',[t.step?t.step_title+' (being done now)':'',...(t.stops||[])].filter(Boolean)),part('It starts',t.starts||[]),
      part('Next',[t.next&&t.next.title?t.next.title:'It decides from there'])),
    part('What else changes',[...(t.goal_words||[]),t.effect,...(t.keeps||[])].filter(Boolean)),
    t.approach&&t.approach!==t.understood&&!t.back?kText('From now on: '+t.approach):null,
    kBar({},yes,mine&&!t.back?kBtn('That\u2019s not it',()=>pursuitRedirect('Say it again',t.understood,'',a.pid)):null,kBtn('Keep it as it was',()=>say(false),{kind:'quiet'})));
  c.dataset.ask=a.id;return c;
}
function pursuitRedirect(title,was,said,pid){
  const i=kInput({rows:4,max:900,value:said||'',label:'What it should do instead',placeholder:'Stop the open evenings. Sell whole evenings to companies nearby.'});
  const go=()=>{const t=i.value.trim();if(t.length<3)return i.focus();sh.close();pursuitDo('redirect',t,'It\u2019s reading that. It says back what it understood first.',null,pid)};
  const sh=kSheet({title:title||'Change direction',sub:was?'It understood: '+was:'It says back what it understood, what stops and what starts. Nothing changes until you say yes.',
    actions:[kBtn('Send',go,{kind:'primary'})]},kField('What should it do instead?',i));
}
/* What it found out before it acted, and later for a step: each question with its answer. */
function pursuitStudy(d){
  const s=d.study||{questions:[]},say={todo:'To come',doing:'Finding out\u2026',done:'Answered',none:'Couldn\u2019t find out'},tone={doing:'acc',done:'ok',none:'warn'};
  return kStack(
    (s.known||[]).length||(s.goals||[]).length?kCard({title:'What Bento had already'},(s.known||[]).length?kLines(s.known):null,
      ...(s.goals||[]).map(g=>kBar({},kBtn('Open \u201c'+g.title+'\u201d in Goals',()=>typeof goalOpen==='function'?goalOpen(g.id):openApp('goals'),{size:'sm'})))):null,
    s.questions.length?kList(s.questions.map(q=>{
      const more=q.answer?kFold(q.q,{open:false},kChip(q.where),kWords(q.answer,true),q.why?kText('It asked because: '+q.why):null):null;
      return kRow({title:more?'':q.q,sub:'',lead:more,meta:[kChip(say[q.state]||q.state,tone[q.state]||'')]})})):kText(d.state==='active'?'It works out what it must know first. That takes a minute or two.':'It hasn\u2019t studied anything yet.'),
    s.file?kBar({},pursuitFile({title:'What it studied',file:s.file},'Read it as one paper')):null);
}
/* What waits for you: the exact thing, readable in full, and the two answers. */
/* everything that waits is shown, but its questions come one at a time: three open at once pushed
   what it did, does and does next off the first screen */
function pursuitAsks(d){
  const every=d.waiting||[],first=every.filter(a=>a.first),brief=every.find(a=>a.kind==='brief');
  if(first.length)return [pursuitFirst(d,first)];
  const all=every.filter(a=>a!==brief),q=all.filter(a=>a.kind==='question'),more=q.slice(1),open=PURSUIT.asks===d.id;
  const one=all.filter(a=>open||!more.includes(a)).map(a=>a.kind==='turn'?pursuitTurn(a):pursuitWaiting(a));
  if(brief&&d.clear&&d.clear.brief)one.unshift(pursuitBrief(d,brief));
  if(more.length&&!open)one.push(kBar({},kBtn(more.length===1?'It has one more question':'It has '+more.length+' more questions',()=>{PURSUIT.asks=d.id;pursuitDrawn(d)},{kind:'quiet',size:'sm'})));
  return one;
}
/* before it starts: what only the person can say, all of it on one card. A tap picks an answer, their own words win, and what is left empty is Bento's to choose */
function pursuitFirst(d,qs){
  const had=PURSUIT.first||(PURSUIT.first={}),box=kStack();
  const draw=()=>box.replaceChildren(...qs.map((a,i)=>{
    const own=kInput({label:'In your own words: '+a.title,placeholder:(a.choices||[]).length?'Or in your own words':'Your answer',value:(a.choices||[]).includes(had[a.id])?'':had[a.id]||'',max:400,on:v=>{had[a.id]=v}});
    return kSec({title:(qs.length>1?(i+1)+'. ':'')+a.title,sub:a.sub},(a.choices||[]).length?kBar({},...a.choices.map(c=>{
      const b=kBtn(c,()=>{had[a.id]=had[a.id]===c?'':c;draw()},{kind:had[a.id]===c?'primary':'',size:'sm'});b.setAttribute('aria-pressed',had[a.id]===c?'true':'false');b.dataset.choice=c;return b})):null,own)}));
  const send=async()=>{
    if(PURSUIT.busy)return;PURSUIT.busy=true;
    try{const answers={};qs.forEach(a=>{answers[a.id]=(had[a.id]||'').trim()});const r=await pursuitApi('/'+encodeURIComponent(d.id)+'/clear','POST',{answers});
      PURSUIT.first=null;toast('\u2713 Thanks. It\u2019s getting ready now.');if(typeof briefLoad==='function')briefLoad();await pursuitDrawn(r)}
    catch(e){toast(e.message||String(e),{kind:'err'});refreshApp('jobs')}finally{PURSUIT.busy=false}};
  draw();
  const go=kBtn('That\u2019s it',send,{kind:'primary',icon:'check'});go.dataset.first='send';
  const c=kCard({title:'Before it starts',sub:'It can go very different ways from here, so it asks first. Leave one empty and Bento chooses, and says what it chose.'},box,kBar({},go));
  c.dataset.first=d.id;return c;
}
/* how it would be done, for a yes: the way, what was weighed, who and with what, what it keeps */
function pursuitHow(d,first){
  const b=d.clear.brief,keeps=b.keeps||[],ways=b.ways||[],people=(b.people||[]).filter(x=>x.job);
  return [kText(b.way),
    b.odds?kNote(b.odds,''):null,...(first||[]),
    ways.length>1?kFold('Ways it weighed ('+ways.length+')',{},kList(ways.map(w=>({title:w.title,sub:[w.for?'For: '+w.for:'',w.against?'Against: '+w.against:''].filter(Boolean).join(' '),meta:w.chosen?[kChip('Chosen','ok')]:[]})))):null,
    people.length?kSec({title:'Who does what'},kList(people.map(x=>({title:x.name,sub:x.job,meta:x.new&&!b.agreed?[kChip('New','acc')]:[]})))):null,
    keeps.length?kSec({title:'What it keeps'},kList(keeps.map(k=>({title:(t=>t[0].toUpperCase()+t.slice(1))(k.table.replace(/_/g,' ')),sub:[k.what,k.when].filter(Boolean).map(t=>t.replace(/\.$/,'')).join('. ')+'. In each row: '+Object.keys(k.columns).map(c=>c.replace(/_/g,' ')).join(', ')+'.'})))):null,
    (b.rules||[]).length?kSec({title:'Rules it holds itself to'},kLines(b.rules)):null,
    b.stops?kText('It stops or asks when: '+b.stops):null];
}
function pursuitBrief(d,a){
  const b=d.clear.brief,say=async yes=>{
    if(PURSUIT.busy)return;PURSUIT.busy=true;
    try{const r=await pursuitApi('/asks/'+encodeURIComponent(a.id),'POST',{yes});toast(yes?'\u2713 It starts now.':'\u2713 It starts with what it has.');if(typeof briefLoad==='function')briefLoad();await pursuitDrawn(r)}
    catch(e){toast(e.message||String(e),{kind:'err'});refreshApp('jobs')}finally{PURSUIT.busy=false}};
  const yes=kBtn('Yes, do it that way',()=>say(true),{kind:'primary',icon:'check'});yes.dataset.ask='yes';
  const c=kCard({title:'How it would be done',sub:'It starts once you say yes. Nothing new is made before that.'},...pursuitHow(d,[
    (b.needs||[]).length?kSec({title:'What your yes adds'},kList(b.needs.map(x=>{const i=x.indexOf(': ');return i>0&&i<60?{title:x.slice(0,i),sub:x.slice(i+2)}:{title:x}}))):null,
    (b.connect||[]).length?kSec({title:'Not connected yet'},kLines(b.connect.map(x=>x.name+(x.for?': '+x.for:'')))):null]),
    kBar({},yes,(b.connect||[]).length?kBtn('Connect a service',()=>openApp('mcp')):null,kBtn('No, use what\u2019s here',()=>say(false),{kind:'quiet'})),
    kText('Want it another way? Write to it, and it thinks again.'));
  c.dataset.brief=d.id;return c;
}
function pursuitWaiting(a){
  const say=async(yes,text)=>{
    if(PURSUIT.busy)return;PURSUIT.busy=true;
    try{const d=await pursuitApi('/asks/'+encodeURIComponent(a.id),'POST',{yes,text});toast(yes===false?'Noted. It works around that.':a.kind==='action'?'\u2713 Doing it now.':'\u2713 Noted.');
      if(typeof briefLoad==='function')briefLoad();await pursuitDrawn(d)}
    catch(e){toast(e.message||String(e),{kind:'err'});refreshApp('jobs')}finally{PURSUIT.busy=false}};
  let c;
  if(a.kind==='question'){
    const i=kInput({label:'Your answer',placeholder:'Your answer',enter:v=>{if(v.trim()){kUsed(i);say(true,v.trim())}}});
    c=kAsk({title:a.title,sub:a.sub,tall:true},[...(a.choices||[]).map(x=>kBtn(x,()=>say(true,x),{size:'sm'})),i,kBtn('Answer',()=>{if(!i.value.trim())return i.focus();const v=i.value.trim();kUsed(i);say(true,v)},{kind:'primary'}),kBtn('I\u2019d rather not say',()=>say(false),{kind:'quiet'})]);
  }else{
    const w={action:['Yes, do it','No'],step:['Yes, go ahead','Not this'],measure:['Yes, count that','No'],real:['Use real money','Stay on paper'],finish:['Yes, it\u2019s reached','Not yet'],unsure:['Yes, it happened','No, it didn\u2019t']}[a.kind]||['Yes','No'];
    const yes=kBtn(w[0],()=>say(true),{kind:'primary'});yes.dataset.ask='yes';
    c=kAsk({title:a.title,sub:a.sub},[a.body?kBtn('Read it',()=>{const sh=kSheet({title:a.title,sub:'Exactly what goes out if you say yes.',actions:[kBtn(w[1],()=>{sh.close();say(false)}),kBtn(w[0],()=>{sh.close();say(true)},{kind:'primary'})]},kWords(a.body,true))}):null,
      a.allow?kBtn('Allow this kind\u2026',()=>pursuitAllow(a),{kind:'quiet'}):null,kBtn(w[1],()=>say(false)),yes]);
  }
  c.dataset.ask=a.id;return c;
}
/* a yes in advance: made from one exact step, so the person sees which parts stay, which may change and what it costs */
function pursuitAllow(a){
  const g=a.allow,fs=g.fields||[],how={},v={each:'',day:'',total:'',times:3,unit:''},nice=n=>n.split('.').pop().replace(/_/g,' ');
  fs.forEach(f=>{how[f.name]=g.amount.includes(f.name)?'amount':g.change.includes(f.name)?'change':'keep'});
  if(g.now)v.each=v.day=Math.ceil(g.now*100)/100;
  const body=kStack(),err=kStack();
  const amount=()=>fs.filter(f=>how[f.name]==='amount'),cost=()=>{const q=amount();return q.length&&q.length<3?q.reduce((x,f)=>x*Number(f.value),1):null};
  const draw=()=>{
    const c=cost(),ask=g.money||amount().length>0,opts=f=>[{value:'keep',label:'Stays the same'},{value:'change',label:'May change'}].concat(f.type==='number'?[{value:'amount',label:'Is what it costs'}]:[]);
    body.replaceChildren(...[kSec({title:'What may be different next time'},kList(fs.map(f=>({title:nice(f.name),sub:String(f.value).slice(0,120),meta:[kSelect(opts(f),how[f.name],x=>{how[f.name]=x;draw()})]})))),
      ask&&!c?kNote('Choose the part that says what it costs, or two that are multiplied. Without it Bento can\u2019t check the amount, so it asks you each time.','warn'):null,
      ask&&c?kSec({title:'Your limits',sub:'This one is '+(v.unit&&v.unit.length<3?v.unit:'')+c.toLocaleString(undefined,{maximumFractionDigits:2})+'. Bento checks them itself, before anything goes out.'},kGrid(120,
        kField('One, at most',kInput({type:'number',value:v.each,on:x=>{v.each=x}})),kField('A day, at most',kInput({type:'number',value:v.day,on:x=>{v.day=x}})),
        kField('In all, at most',kInput({type:'number',value:v.total,placeholder:'No limit',on:x=>{v.total=x}})),kField('Times a day',kInput({type:'number',value:v.times,on:x=>{v.times=x}})),
        kField('In',kInput({value:v.unit,max:12,placeholder:'$ or credits',on:x=>{v.unit=x}})))):null,
      ask?null:kSec({title:'Your limit'},kGrid(120,kField('Times a day',kInput({type:'number',value:v.times,on:x=>{v.times=x}}))))].filter(Boolean));
    go.disabled=ask&&!c};
  const go=kBtn('Yes, and allow this kind',async()=>{
    if(PURSUIT.busy)return;PURSUIT.busy=true;go.disabled=true;
    try{const allow={amount:amount().map(f=>f.name),change:fs.filter(f=>how[f.name]==='change').map(f=>f.name),each:v.each,day:v.day,total:v.total===''?null:v.total,times:+v.times||3,unit:v.unit};
      const d=await pursuitApi('/asks/'+encodeURIComponent(a.id),'POST',{yes:true,allow});sh.close();toast('\u2713 Doing it now. It won\u2019t ask for ones like it, inside your limits.');
      if(typeof briefLoad==='function')briefLoad();await pursuitDrawn(d)}
    catch(e){err.replaceChildren(kNote(e.message||String(e),'err'))}finally{PURSUIT.busy=false;go.disabled=false}
  },{kind:'primary'});
  go.dataset.ask='allow';draw();
  const sh=kSheet({title:'Allow this kind',sub:a.title,actions:[kBtn('Cancel',()=>sh.close()),go]},body,err,kText('Anything with a part you haven\u2019t seen, or over a limit, still asks. You can take it back any time.'));
}
/* what it may do by itself, and where money stops */
function pursuitMay(d){
  const al=d.allows||[],ch=d.reads||[],f=d.floor||{},money=al.some(a=>a.risk==='money')||(d.risks||[]).includes('money');
  const pick={i:Math.max(0,ch.findIndex(c=>c.read===f.read&&c.path===f.path)),low:f.low===undefined?'':f.low};
  return kCard({title:'What it may do without asking',sub:al.length?'Inside your limits. Everything else that leaves this computer asks you.':'Nothing that leaves this computer yet. When it asks, press Allow this kind.'},
    al.length?kList(al.map(a=>({title:a.title,sub:(x=>x[0].toUpperCase()+x.slice(1))(a.words.replace(a.title+', ',''))+'. '+a.today+'.',meta:[kBtn('Take it back',()=>pursuitDo('disallow','','\u2713 It asks you first again.',{id:a.id}),{size:'sm'})]}))):null,
    money&&f.words?kBar({},kText('Money stops when '+f.words+' is '+Number(f.low).toLocaleString()+' or less.'),kBtn('Take the stop away',()=>pursuitDo('floor','','\u2713 Saved.'),{kind:'quiet',size:'sm'})):null,
    money&&!f.words&&ch.length?kGrid(180,kField('Stop spending when this',kSelect(ch.map((c,i)=>({value:String(i),label:c.words+' ('+Number(c.n).toLocaleString()+')'})),String(pick.i),x=>{pick.i=+x})),
      kField('Falls to',kInput({type:'number',value:pick.low,on:x=>{pick.low=x}}))):null,
    money&&!f.words&&ch.length?kBar({},kBtn('Set the stop',()=>pursuitDo('floor','','\u2713 Saved. It reads that number before it spends.',{read:ch[pick.i].read,path:ch[pick.i].path,low:pick.low}))):null,
    money&&!f.words&&!ch.length?kText('Once it has read your balance from a connected service, you can set where money stops.'):null);
}
/* what a step made, kept as a file by Bento: read here, on a phone too */
function pursuitFile(s,label){
  if(!s||!s.file)return null;
  return kBtn(label||'Read what it made',async()=>{
    let t='';try{const r=await fetch(fileGetURL(s.file));if(!r.ok)throw 0;t=(await r.text()).replace(/^# .*\n+/,'')}catch(e){return toast('That file can\u2019t be read. It may have been moved.',{kind:'err'})}
    kSheet({title:s.title,sub:s.file.split('/').slice(-3).join('/'),wide:true,actions:[kBtn('Download',()=>fileDownload(s.file))]},kWords(t,true))},{kind:'quiet',size:'s'});
}
function pursuitCourse(d){
  if(d.now_n==null&&d.to_n==null)return null;
  const s=d.standing,r=x=>Math.round(x*10)/10;
  return kCourse({n:d.now_n,unit:d.unit,to:d.to_n,from:d.from_n,start:d.created_at,now:d.at,points:d.points,band:d.course||[],end:d.due?pursuitDay(d.due):'',
    words:[d.now_n==null?'Not counted yet.':(d.unit||'')+' now.'+(s.low!=null?' Expected '+(r(s.low)===r(s.high)?r(s.low):Math.floor(s.low)+' to '+Math.ceil(s.high))+' by today.':''),[d.now_src,d.now_ago].filter(Boolean).join(', ')]});
}
/* Every line it kept, newest first, all of them or one kind. One that was a decision opens: why, what it
   expected, what happened, and what it chose not to do. */
async function pursuitShow(k){
  PURSUIT.show=k;PURSUIT.shown=null;
  if(k)try{PURSUIT.shown=(await pursuitApi('/'+encodeURIComponent(PURSUIT.sel)+'/log?show='+k)).log}catch(e){PURSUIT.show=''}
  refreshApp('jobs');
}
function pursuitDid(d){
  const all=PURSUIT.show&&PURSUIT.shown?PURSUIT.shown:d.log||[];
  const rows=all.map(x=>{
    const more=[x.why?'Why: '+x.why:'',x.expect?'It expected: '+x.expect:'',x.happened?'What happened: '+x.happened:'',x.fair||'',
      ...(x.dropped||[]).map(o=>'Not chosen: '+o.title+(o.why?'. '+o.why:''))].filter(Boolean);
    return {when:x.when,text:x.text+(x.times?' '+x.times+' times running.':'')+(x.read_by?' (read by '+x.read_by.replace(/^@/,'')+' while it worked)':''),tone:x.kind==='you'?'you':'',more,act:x.kind==='result'?pursuitFile({title:x.text,file:x.file}):null}});
  return kStack(kSeg([{value:'',label:'All'},{value:'decisions',label:'Decisions'},{value:'results',label:'Results'},{value:'thinking',label:'Beliefs'},{value:'yours',label:'Yours'}],PURSUIT.show,pursuitShow),
    rows.length?kLog(rows):kText(PURSUIT.show?'None yet.':'Nothing yet. It writes down each thing it decides, and why.'));
}
/* The ways it has worked, the one now first. An earlier one can be gone back to. */
function pursuitWays(d){
  const ws=d.approaches||[];if(!ws.length)return null;
  return kSec({title:'How it goes about it',sub:'Every way it has worked, with what came of it.',actions:d.state==='active'||d.state==='paused'?[kBtn('Change direction',()=>pursuitRedirect())]:[]},
    kList(ws.map(x=>kRow({title:x.approach,sub:[x.when,x.by==='you'?'you chose it':'',x.steps+(x.steps===1?' step':' steps'),x.moved].filter(Boolean).join(' \u00b7 '),
      meta:[x.now?kChip('Now','ok'):d.state==='active'||d.state==='paused'?kBtn('Go back to this',()=>pursuitDo('back','','Check what that means, then say yes.',{ver:x.ver}),{size:'sm'}):null].filter(Boolean)}))));
}
function pursuitPlan(d){
  const v={},lim={...d.limits},num=k=>x=>{lim[k]=+x||0;v.limits=lim};
  const save=kBtn('Save',async()=>{if(!Object.keys(v).length)return toast('Nothing has changed');
    try{PURSUIT.one=await pursuitApi('/'+encodeURIComponent(d.id),'PUT',v);toast('\u2713 Saved. It takes this into account now.');refreshApp('jobs')}catch(e){toast(e.message||String(e),{kind:'err'})}},{kind:'primary'});
  const u=d.used||{};
  return kStack(d.clear&&d.clear.brief&&d.clear.brief.agreed?kCard({title:'How it\u2019s done',sub:'What you agreed to.'},...pursuitHow(d)):null,
    d.clear&&((d.clear.settled||[]).length||(d.clear.asked||[]).length)?kCard({title:'What was settled first'},kList([...(d.clear.asked||[]).filter(x=>x.state!=='waiting').map(x=>({title:x.q,sub:x.answer||'Left to Bento'})),...(d.clear.settled||[]).map(x=>({title:x.about,sub:x.is+' ('+x.from+')'}))])):null,
    pursuitWays(d),pursuitMay(d),
    kCard({title:'How often it asks you',sub:'What leaves this computer asks every time, unless you allowed that kind above.'},kSelect(Object.entries(d.confirm_words||{}).map(([value,label])=>({value,label})),d.confirms,k=>pursuitDo('confirms',k,'\u2713 Saved.'))),
    kCard({title:'The goal'},kField('Reached when',kInput({value:d.target,max:200,on:x=>{v.target=x}})),kField('How it\u2019s counted',kInput({value:d.measure,max:200,on:x=>{v.measure=x}})),
      kGrid(150,kField('To reach',kInput({type:'number',value:d.to_n,on:x=>{v.to_n=x===''?null:+x}})),kField('By',kInput({type:'date',value:d.due,on:x=>{v.due=x}})))),
    kCard({title:'Limits, a day',sub:'Only you can change these.'},kGrid(150,
      kField('Looks',kInput({type:'number',value:lim.looks_day,on:num('looks_day')}),u.looks+' today'),
      kField('Posts and messages',kInput({type:'number',value:lim.sends_day,on:num('sends_day')}),u.sends+' today'),
      kField('AI tokens',kInput({type:'number',value:lim.tokens_day,on:num('tokens_day')}),Number(u.tokens||0).toLocaleString()+' today'),
      kField('Minutes between looks',kInput({type:'number',value:lim.gap_min,on:num('gap_min')}))),
      kField('Open hours of what it acts on',kInput({value:d.hours_words==='any time'?'':d.hours_words,max:80,placeholder:'mon-fri 09:15-15:30',on:x=>{v.hours=x}}),'A market or a shop. It studies and plans at any hour, and only does what needs it open then.')),
    (d.connected||[]).length?kCard({title:'Connected services it may use',sub:'It can look by itself. Changing something asks, or keeps to what you allowed above.'},
      ...d.connected.map(n=>kCheck(n,(v.services||d.services||[]).includes(n),x=>{v.services=(v.services||d.services||[]).filter(y=>y!==n).concat(x?[n]:[])}))):null,
    kBar({},save,kBtn('Its team, permissions and runs',()=>jobStudio(d.flow,true)),
      d.state==='active'||d.state==='paused'?kBtn('It\u2019s reached',()=>pursuitDo('reached','','\u2713 Reached. Well done.'),{kind:'quiet'}):null,
      d.state==='active'||d.state==='paused'?kBtn('End it',async()=>{if(await osConfirm('End \u201c'+d.title+'\u201d?','It stops for good. What it did and learned stays here.'))pursuitDo('end','','Ended.')},{kind:'quiet'}):null,
      kBtn('Delete',async()=>{if(!await osConfirm('Delete \u201c'+d.title+'\u201d?','What it did and learned goes too. Pause keeps it.',{danger:true,confirmText:'Delete'}))return;
        try{await pursuitApi('/'+encodeURIComponent(d.id),'DELETE');toast('\u2713 Deleted');await pursuitLoad();jobGo('list')}catch(e){toast(e.message,{kind:'err'})}},{kind:'danger',icon:'k_trash'})));
}
/* What it believes, and what the person says about it: theirs wins, and the results are still counted. */
async function pursuitBelief(body,said){
  try{PURSUIT.one=await pursuitApi('/'+encodeURIComponent(PURSUIT.sel)+'/belief','POST',body);toast(said);refreshApp('jobs');return true}
  catch(e){toast(e.message||String(e),{kind:'err'});return false}
}
function pursuitBeliefSheet(b){
  const you=b.source==='you',own=b.mark==='added'||b.mark==='edited';
  const i=kInput({rows:2,max:160,value:b.text,label:'What is true'});
  const go=(body,said)=>{sh.close();pursuitBelief({id:b.id,...body},said)};
  const sh=kSheet({title:own?'You told it this':'Is this right?',sub:b.words,
    actions:[own?kBtn('Take it out',()=>go({forget:true},'Taken out.'),{kind:'quiet'}):you?kBtn('Leave it to the evidence',()=>go({mark:''},'\u2713 It goes by the evidence again.'),{kind:'quiet'}):null,
      own||b.mark==='wrong'?null:kBtn('Not true',()=>go({mark:'wrong'},'\u2713 It works as if that isn\u2019t true.')),own||b.mark==='right'?null:kBtn('That\u2019s right',()=>go({mark:'right'},'\u2713 It counts on that now.'),{kind:'primary'})].filter(Boolean)},
    kLines([b.evidence&&!you?'Behind it: '+b.evidence:'',b.wrong_if?'It would be wrong if: '+b.wrong_if:'',b.cases?kCount(b.cases,'result has','results have')+' counted towards it.':'']),
    kField('Or say it better',i),kBar({},kBtn('Save my words',()=>{const t=i.value.trim();if(!t||t===b.text)return i.focus();go({text:t},'\u2713 It works by your words now.')})));
}
function pursuitKnowSheet(){
  const i=kInput({rows:3,max:160,label:'What it should know',placeholder:'The room holds ten people'});
  const go=async()=>{const t=i.value.trim();if(!t)return i.focus();if(await pursuitBelief({text:t},'\u2713 It counts on that from now on.'))sh.close()};
  const sh=kSheet({title:'What should it know?',sub:'One thing that is true. It counts for more than anything it worked out itself.',actions:[kBtn('Tell it',go,{kind:'primary'})]},kField('What is true',i));
}
function pursuitSide(d,open){
  const sent=()=>{const t=i.value.trim();if(!t){i.focus();return ''}kUsed(i);i.value='';return t};
  const tell=()=>{const t=sent();if(t)pursuitDo('say',t,d.doing&&d.doing.run_id?'\u2713 Whoever is working hears that at their next step.':'\u2713 It hears that now.')};
  const turn=()=>{const t=i.value.trim();if(!t)return pursuitRedirect();sent();pursuitDo('redirect',t,'It\u2019s reading that. It says back what it understood first.')};
  const i=kInput({rows:2,label:'Write to it',placeholder:'Write to it, any time',max:900});
  i.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();tell()}};
  return kStack(open?kCard({title:'Write to it'},i,kBar({},kBtn('Send',tell,{kind:'primary'}),kBtn('Change direction',turn))):null,
    kSec({title:'What it believes',sub:(d.beliefs||[]).length?'Press one to say it\u2019s right, wrong, or better put.':'',actions:open?[kBtn('Add',pursuitKnowSheet,{icon:'plus',size:'sm'})]:[]},
    (d.beliefs||[]).length?kStack(...d.beliefs.map(b=>{const you=b.source==='you';
      const c=kCard({on:()=>pursuitBeliefSheet(b),label:'Belief: '+b.text,title:b.text,foot:[kChip(b.label,b.mark==='wrong'?'err':you?'acc':''),b.doubt?kChip('Results disagree','warn'):null].filter(Boolean)},
        you?kText(b.words):kMeter(b.sure/100,b.evidence||'Nothing behind it yet.'));c.dataset.belief=b.id;return c})):kCard({sunk:true},kText('Nothing yet. What it thinks will work, and how sure it is, shows here once it has studied.'))));
}
