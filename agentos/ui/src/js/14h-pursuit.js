/* ================= What Bento thinks about a goal ==========================================================
   The thinking sits on the goal (docs/design/goals-think-missions-do.md): pursuit.py and pursuitrun.py, /api/pursuits. This file
   draws every part of it, and the goal's page (27i) puts them together: what waits for you, a change of direction said back
   with what happens to each mission, what it weighed, studied, keeps, knows and ran (pursuitmind.py), its limits, and an answer
   to anything asked about it. All of it can be steered from here: correct a belief, choose or drop the next step, or send it
   another way. One mission it sent out has its own page (14i).

   Built from the kit: text nodes only, because the goal, its steps and its beliefs are a model's or a person's words.
   GUI and phone: this. SUI: identical. TUI: `bento goals think` and `bento mission`. State is `var`. */
var PURSUIT={more:{},summed:'',d:null,sel:'',one:null,asks:'',tab:'',show:'',shown:null,said:'',draft:null,drafting:false,err:'',busy:false,seen:'',since:'',mind:{},shut:{},ran:'',asking:'',box:null};

async function pursuitApi(path,method,body){
  return apiJSON('/api/pursuits'+(path||''),method?{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})}:undefined);
}
async function pursuitLoad(){try{PURSUIT.d=await pursuitApi()}catch(e){PURSUIT.d=PURSUIT.d||{pursuits:[]}}return PURSUIT.d}
function pursuitOf(flow){return ((PURSUIT.d||{}).pursuits||[]).find(p=>p.flow===flow)}
/* another goal's thinking is on screen now: what was open or being asked belongs to the one before */
function pursuitTake(p){
  if(PURSUIT.sel!==p.id)Object.assign(PURSUIT,{tab:'',show:'',shown:null,mind:{},shut:{},ran:'',asking:'',seen:'',since:'',asks:''});
  PURSUIT.sel=p.id;PURSUIT.one=p;
  if(PURSUIT.seen!==p.id){PURSUIT.seen=p.id;PURSUIT.since=p.since;pursuitApi('/'+encodeURIComponent(p.id)+'/seen','POST',{}).catch(()=>{})}
}
/* from anywhere that names it (the Brief, a notice, Home, an old message): it lives on its goal */
async function pursuitOpen(id){
  let p=((PURSUIT.d||{}).pursuits||[]).find(x=>x.id===id);
  if(!p)try{p=await pursuitApi('/'+encodeURIComponent(id))}catch(e){return toast(e.message||String(e),{kind:'warn'})}
  if(p.goal_id)goalOpen(p.goal_id);else openApp('goals');
}
/* the set-up page with a goal already in it: a company's own, or one kept in Goals */
function pursuitNew(said,extra){
  Object.assign(PURSUIT,{said:said||'',draft:null,err:'',extra:extra||null});
  openApp('goals');GOALS.view='set';goalPaint();
  if(said)pursuitDraft();
}
/* the page it is on drawn again; with `fresh`, read again first */
function pursuitPaint(){if(GOALS.view==='one'||GOALS.view==='mind')goalPaint()}
function pursuitTab(t){PURSUIT.tab=t;goalMind()}
/* something it waits on was asked or answered: said now, not at the next look at it */
function pursuitSoon(){if(goalRoot()&&GOALS.view!=='list')setTimeout(goalLoad,250);if(winsOf('jobs').length&&JOBS.view==='mission')setTimeout(()=>refreshApp('jobs'),250)}
/* everything that shows it, drawn again after something changed it */
async function pursuitDrawn(){
  await pursuitLoad();if(winsOf('jobs').length)refreshApp('jobs');
  if(goalRoot())await goalLoad();else await goalsList(true);
}

/* ---- setting one up ---- */
function pursuitDay(d){try{return new Date(d+'T12:00').toLocaleDateString(undefined,{day:'numeric',month:'long',year:new Date(d).getFullYear()===new Date().getFullYear()?undefined:'numeric'})}catch(e){return d}}
async function pursuitDraft(){
  const said=(PURSUIT.said||'').trim();if(said.length<4)return toast('Say what you want to reach',{kind:'warn'});
  if(PURSUIT.drafting)return;
  PURSUIT.drafting=true;PURSUIT.err='';goalPaint();
  try{PURSUIT.draft=await pursuitApi('/draft','POST',{text:said,...(PURSUIT.extra||{})})}catch(e){PURSUIT.err=e.message||String(e)}
  PURSUIT.drafting=false;goalPaint();
}
var PURSUIT_ASKS={money:'Spend or trade money',post:'Post in public',message:'Message people',device:'Switch things in the room',outside:'Change something in a connected service'};
/* The draft lives in PURSUIT.draft and every field writes into it: the page is drawn again under
   whoever is filling it in. */
/* Whether the first day's studying and planning count towards that day's AI: the person's choice, here and on the limit question. */
function pursuitSetupCheck(on,used,set){
  const c=kCheck('Count setting up in the first day\u2019s AI'+(used?' ('+Number(used).toLocaleString()+' used setting up, counted apart)':''),on,set);c.dataset.limit='setup';return c;
}
function pursuitForm(d){
  const set=k=>v=>{d[k]=v},n=k=>v=>{d[k]=v===''?null:+v},lim=k=>v=>{d.limits[k]=+v||0};
  const go=kBtn('Start',async()=>{
    if(PURSUIT.busy)return;PURSUIT.busy=true;go.disabled=true;
    try{const r=await pursuitApi('','POST',{...d,company:d.company||'none'});Object.assign(PURSUIT,{draft:null,said:'',extra:null});await pursuitLoad();
      toast('\u2713 Started. It\u2019s getting ready now.');goalOpen(r.pursuit.goal_id)}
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
    d.free_words?kCheck(d.free_words,!!d.free,x=>{d.free=x;if(d.free_gap)d.open=x}):null,
    d.company?kText('They work at '+d.company+'.'):null,
    (d.connected||[]).length?kText('Connected services it may use:',true):null,
    ...(d.connected||[]).map(n=>kCheck(n+'. It can look by itself; changing something asks.',(d.services||[]).includes(n),x=>{d.services=(d.services||[]).filter(y=>y!==n).concat(x?[n]:[])}))),
    kCard({},kText('Limits, a day',true),kGrid(130,
      kField('Looks',kInput({type:'number',value:d.limits.looks_day,on:lim('looks_day')}),'How often it wakes up'),
      kField('Posts and messages',kInput({type:'number',value:d.limits.sends_day,on:lim('sends_day')}),'Each is still asked'),
      kField('AI tokens',kInput({type:'number',value:d.limits.tokens_day,on:lim('tokens_day')}),'Then it sleeps until tomorrow')),
      pursuitSetupCheck(d.limits.setup_day!==0,0,x=>{d.limits.setup_day=x?1:0}),
      kText('Studying and planning can use most of a day\u2019s AI. Unticked, they get the same amount of their own.')));
  return kStack(kHead({back:{label:'Goals',on:()=>{PURSUIT.draft=null;goalBack()}},title:'Ready when you are',sub:d.first?'First it would: '+d.first:'It gets ready first, then picks its first step.',mark:{icon:'k_flag'},tint:GOAL_TINTS[1]}),
    kSplit('1fr',left,right),why,kBar({},go,kBtn('Not now',()=>{Object.assign(PURSUIT,{draft:null,said:'',extra:null});goalBack()},{kind:'quiet'})));
}

/* `pid` is another mission than the one on this page: the one on a goal's */
async function pursuitDo(action,text,said,more,pid){
  try{const d=await pursuitApi('/'+encodeURIComponent(pid||PURSUIT.sel)+'/do','POST',{action,text,...(more||{})});if(said)toast(said);await pursuitDrawn(d);return d}
  catch(e){toast(e.message||String(e),{kind:'err'});return null}
}
/* What it is doing now, in a few words, comes from the server (pursuitmind.status): the page, the list, a phone and a
   terminal say the same. [tone, icon, where it is in its round] */
var PURSUIT_NOW={yes:['you','bell',2],question:['you','k_chat',2],working:['busy','zap',2],thinking:['busy','sparkles',1],studying:['busy','k_book',0],
  reading:['busy','sparkles',1],asleep:['rest','moon',4],paused:['rest','k_pause',-1],reached:['done','check',-1],ended:['rest','k_flag',-1]};
/* somebody is at it this minute: the stage it's on turns, here and on its goal's page */
function pursuitBusy(d){return d.state==='active'&&(PURSUIT_NOW[(d.status||{}).state]||[])[0]==='busy'}
/* it is over: how it went, and the next stretch one tap away, in the same mission with all it knows */
function pursuitOnward(d){
  const g=d.grow||{},a=(d.waiting||[]).find(x=>x.kind==='onward'),aims=(g.onward||{}).aims||[];
  if(g.thinking_next)return kCard({title:'Looking back at the whole of it'},kText('In a minute it says what it learned and what could come next.'));
  if(!a)return kAsk({title:'Take it further?',sub:'It looks back at what it learned and offers what to aim for next.'},[kBtn('What could come next?',()=>pursuitDo('rethink','','It\u2019s thinking about it.'),{kind:'primary'})]);
  const say=async(yes,text)=>{if(PURSUIT.busy)return;PURSUIT.busy=true;
    try{const r=await pursuitApi('/asks/'+encodeURIComponent(a.id),'POST',{yes,text});toast(yes?'\u2713 On it. It studies the new stretch first.':'\u2713 Finished.');if(typeof briefLoad==='function')briefLoad();await pursuitDrawn(r)}
    catch(e){toast(e.message||String(e),{kind:'err'});pursuitPaint()}finally{PURSUIT.busy=false}};
  const own=kInput({label:'Something else to aim for',placeholder:'Something else, in your own words',max:300,enter:v=>{if(v.trim()){kUsed(own);say(true,v.trim())}}});
  const c=kSec({title:'What next?',sub:a.sub},kGrid(230,...aims.map(x=>{const b=kBtn('Go on to this',()=>say(true,x.words),{kind:'primary',size:'sm'});b.dataset.aim=x.words;return kCard({title:x.words,sub:x.why,body:x.due?'By '+pursuitDay(x.due)+'.':''},kBar({},b))})),
    kBar({},own,kBtn('It\u2019s finished',()=>say(false),{kind:'quiet'})));
  c.dataset.onward=d.id;return c;
}
/* one part of its mind, asked for when it is looked at and again while it is open */
function pursuitMind(part,step){
  const k=PURSUIT.sel+'/'+part+(step?'/'+step:''),h=PURSUIT.mind[k]||(PURSUIT.mind[k]={v:null,at:0});
  if(Date.now()-h.at>5000){h.at=Date.now();
    pursuitApi('/'+encodeURIComponent(PURSUIT.sel)+'/mind?part='+part+(step?'&step='+encodeURIComponent(step):'')).then(v=>{if(JSON.stringify(v)===JSON.stringify(h.v))return;h.v=v;pursuitPaint()})
      .catch(e=>{if(!h.v){h.v={error:e.message||String(e)};pursuitPaint()}})}
  return h.v;
}
function pursuitWith(part,step,draw){const v=pursuitMind(part,step);return !v?kText('Looking\u2026'):v.error?kNote(v.error,'warn'):draw(v)}

/* ---- work as it happens ---- */
/* the approval card every face shows, made once and moved into each repaint, or what is typed on it is lost */
function pursuitCardBox(id){
  const ev=APPROVALS[id];if(!ev)return kBar({},kBtn('Show it',()=>approvalReveal(id),{kind:'primary'}));
  if(!PURSUIT.box||PURSUIT.box.id!==id){PURSUIT.box={id,el:buildApprovalBox(ev,true)};document.querySelectorAll('[id="ap-'+id+'"].ap-float').forEach(f=>{f.remove();popsFit()})}
  return kHold(PURSUIT.box.el);
}
function pursuitTrail(rows,keep,newest){
  return kTrail(rows.map(r=>({who:r.who==='Bento'?'':r.who,what:r.what,detail:r.detail,came:r.going&&r.asks?'Waits for your yes.':/^\s*[{\[]/.test(r.came||'')?'':r.came,took:r.took,since:r.going?r.at:0,state:r.going?(r.asks?'wait':'going'):r.ok?'ok':'bad'})),{keep,newest});
}

/* ---- what it has been thinking ---- */
var PURSUIT_HIT={inside:['As expected','ok'],above:['Better than expected','ok'],below:['Less than expected','warn'],unknown:['Can\u2019t be judged','']};
function pursuitThinks(d){
  const nx=d.next?kCard({eyebrow:d.next.yours?'Next, chosen by you':'What it means to do next',title:d.next.title,body:d.next.sub},pursuitNextActs(d)):null;
  // its looks, and what they changed. What it set out with is in What it knows and in Research
  const own=l=>l.slice(0,l.map(t=>t.kind).lastIndexOf('decision')+1);
  return kStack(nx,pursuitWith('thinking','',v=>own(v.thoughts).length?kThoughts(own(v.thoughts).map((t,i)=>{
    const h=PURSUIT_HIT[t.hit],op=PURSUIT.shut[t.id];
    return {when:t.when,title:t.kind==='decision'?t.chose+(t.times>1?', '+t.times+' times running':''):t.text,saw:!!t.saw,open:op===undefined?i<2:op,onOpen:x=>{PURSUIT.shut[t.id]=x},chip:h?kChip(h[0],h[1]):t.kind==='belief'?kChip('Changed its mind'):t.kind==='plan'?kChip('Its plan'):null,
      opts:(t.options||[]).length>1?t.options.map(o=>({title:o.title,why:o.why,on:o.picked})):[],
      parts:[['What it saw',t.saw],['Why this one',t.kind==='decision'?t.why:''],['What it expected',t.expect],['What happened',t.happened]]}})):kText('Nothing yet. Each time it looks, what it saw, what it weighed up and why it chose shows here.')),
    kFold('Every line it kept',{},pursuitDid(d)));
}

/* ---- what it stands on ---- */
function pursuitData(d){return pursuitWith('data','',v=>{
  const files=v.files.map(f=>({lead:kMark(f.ext==='py'?'terminal':'k_book','var(--acc)','sm'),title:f.name,sub:jobAgo(f.mtime)+' \u00b7 '+(f.size<1024?f.size+' bytes':Math.round(f.size/1024)+' KB'),
    on:()=>['md','txt','csv','json','py','html'].includes(f.ext)?pursuitRead({title:f.name,file:f.path}):fileDownload(f.path)}));
  return kStack(v.tables.length?kSec({title:'Records it keeps'},kGrid(230,...v.tables.map(t=>kCard({title:t.name[0].toUpperCase()+t.name.slice(1),sub:kCount(t.rows||0,'row','rows')},kText(t.columns.join(', ')))))):null,
    v.reads.length?kSec({title:'Numbers it read'},kList(v.reads.map(r=>({title:r.words,meta:[kText(Number(r.n).toLocaleString()),r.ago]})))):null,
    v.files.length?kSec({title:'Files it made'},kList(files)):null,
    v.points.length?kSec({title:'How the number moved'},kLog(v.points.slice(-12).reverse().map(p=>({when:kDayName(p.at),text:Number(p.n).toLocaleString()+(v.unit?' '+v.unit:'')+(p.src?', from '+p.src:'')})))):null,
    v.tables.length||v.reads.length||v.files.length||v.points.length?null:kText('Nothing yet. The numbers, records and files it keeps show here.'))})}
function pursuitKnows(d){
  const open=d.state==='active'||d.state==='paused';
  return kStack(kSec({title:'What it believes',sub:(d.beliefs||[]).length?'Press one to say it\u2019s right, wrong, or better put.':'',actions:open?[kBtn('Add',pursuitKnowSheet,{icon:'plus',size:'sm'})]:[]},
    (d.beliefs||[]).length?kGrid(260,...d.beliefs.map(b=>{const you=b.source==='you';
      const c=kCard({on:()=>pursuitBeliefSheet(b),label:'Belief: '+b.text,title:b.text,foot:[kChip(b.label,b.mark==='wrong'?'err':you?'acc':''),b.doubt?kChip('Results disagree','warn'):null].filter(Boolean)},
        you?kText(b.words):kMeter(b.sure/100,b.evidence||'Nothing behind it yet.'));c.dataset.belief=b.id;return c})):kText('Nothing yet. What it thinks will work, and how sure it is, shows here once it has studied.')),
    pursuitWith('knows','',v=>kStack(v.learned.length?kSec({title:'What its results taught it'},kList(v.learned.map(x=>({title:x.words,sub:'From \u201c'+x.title+'\u201d',meta:(h=>h?[kChip(h[0],h[1])]:[])(PURSUIT_HIT[x.hit])})))):null,
      v.memory.length?kSec({title:'What it remembers'},kList(v.memory.map(m=>({title:m.text,meta:[jobAgo(m.at)]})))):null,
      v.facts.length?kSec({title:'Facts in its graph'},kLines(v.facts)):null)));
}
/* ---- everything it ran ---- */
function pursuitRan(d){return pursuitWith('ran','',v=>v.steps.length?kStack(...v.steps.map(s=>{
  const open=PURSUIT.ran===s.id,h=PURSUIT_HIT[s.hit],state={doing:['Running now','acc'],cut:['Cut off','warn'],failed:['Didn\u2019t work','err'],skipped:['Stopped','']}[s.state];
  const c=kCard({eyebrow:['Mission '+s.n,s.when,s.took?'took '+s.took:''].filter(Boolean).join(' \u00b7 '),title:s.title,sub:s.used?s.used+'.':''},
    s.words||s.result?kText(s.words||s.result):null,open?pursuitWith('ran',s.id,x=>x.steps[0]&&x.steps[0].rows.length?pursuitTrail(x.steps[0].rows,30):kText('What it did in this one wasn\u2019t kept.')):null,
    kBar({},h?kChip(h[0],h[1]):state?kChip(state[0],state[1]):null,pursuitFile(s),s.count?kBtn(open?'Fold it away':'Show '+kCount(s.count,'step','steps'),()=>{PURSUIT.ran=open?'':s.id;pursuitPaint()},{kind:'quiet',size:'sm'}):null,kBtn('Open it',()=>missionOpen(s.id),{kind:'quiet',size:'sm'})));
  c.dataset.ran=s.id;return c})):kText('It hasn\u2019t run anything yet.'))}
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
/* A change of direction, said back before anything changes. */
function pursuitTurn(a){
  const t=a.turn||{},mine=t.by==='you',moved=!!t.was&&Object.keys(t.was).length>0,rows=(t.rows||[]).filter(r=>r.do!=='carry'||(t.rows||[]).length<6);
  const say=async yes=>{if(PURSUIT.busy)return;PURSUIT.busy=true;
    try{const d=await pursuitApi('/asks/'+encodeURIComponent(a.id),'POST',{yes});toast(yes?'\u2713 It goes that way from now on.':moved?'\u2713 The goal is back to what it was.':'It carries on as it was.');
      if(typeof briefLoad==='function')briefLoad();await pursuitDrawn(d)}
    catch(e){toast(e.message||String(e),{kind:'err'});pursuitPaint()}finally{PURSUIT.busy=false}};
  const part=(name,rows)=>rows.length?kStack(kText(name,true),kLines(rows)):null;
  const yes=kBtn('Yes, go this way',()=>say(true),{kind:'primary',icon:'check'});yes.dataset.ask='yes';
  const no=kBtn(moved?'Put the goal back':'Keep it as it was',()=>say(false));no.dataset.ask='no';
  // the change itself is the title, and what goes with it is under it: three bold lines were read as one block
  const say_=t.understood||a.title,at=say_.length>120?(say_.search(/[.!?] /)+1):0,head=at>20?say_.slice(0,at):say_,rest=at>20?say_.slice(at).trim():'';
  const road=(t.road||[]).filter(x=>x.title);
  const c=kCard({selected:true,big:true,eyebrow:moved?'You changed the goal, so the way there changes':mine?'Before it changes direction':'It wants to change direction',title:head,sub:rest,
      body:t.unread?'Bento couldn\u2019t work out the details, so these are your own words.':mine?'Nothing moves until you say yes.':'It carries on as it is until you answer.'},
    moved&&(t.goal_words||[]).length?kLines(t.goal_words):null,
    rows.length?kList(rows.map(pursuitMoves)):null,
    rows.length?null:kGrid(200,part('It stops',[t.step?t.step_title+' (being done now)':'',...(t.stops||[])].filter(Boolean)),part('It starts',t.starts||[])),
    t.next&&t.next.title&&!rows.some(r=>r.do==='new')?kText('Next: '+t.next.title.replace(/\.$/,'')+'.'):null,
    road.length?kSec({title:'The way there, after your yes'},kRoad(road.map(x=>({title:x.title,state:x.state==='todo'?'':x.state,sub:x.state==='now'?'':x.done_when||''})))):null,
    part('What else changes',[...(moved?[]:t.goal_words||[]),t.effect,...(t.keeps||[])].filter(Boolean)),
    t.approach&&t.approach!==t.understood&&!t.back?kText('From now on: '+t.approach):null,
    kBar({},yes,no,mine&&!t.back?kBtn('Say it another way',()=>pursuitRedirect('Say it another way',t.understood,'',a.pid),{kind:'quiet'}):null),
    mine&&!t.back?kTrack(['Asked','Read','You check','On it','Result'].map((label,i)=>({label,state:i<2?'done':i===2?'now':''}))):null);
  c.dataset.ask=a.id;if(moved)c.dataset.moved='goal';return c;
}
/* what a change does to one mission */
var PURSUIT_MOVES={carry:['Carries on','ok'],change:['Changes','acc'],stop:['Stops','warn'],new:['New','acc']};
function pursuitMoves(r){
  const m=PURSUIT_MOVES[r.do]||PURSUIT_MOVES.carry,own=r.kind==='own';
  const x=kRow({lead:kMark(own?'clock':'zap',own?GOAL_TINTS[3]:GOAL_TINTS[1],'sm'),title:r.title,sub:(r.note?(r.how?r.how.replace(/[.]$/,'')+'. ':'')+r.note:'')||(own&&r.do==='stop'?'It no longer feeds this goal. It keeps running for you. '+(r.how||''):r.how||(r.do==='carry'?'The same work still helps.':'')),meta:[kChip(m[0],m[1])]});
  x.dataset.move=r.do;return x;
}
function pursuitRedirect(title,was,said,pid){
  const i=kInput({rows:4,max:900,value:said||'',label:'What it should do instead',placeholder:'Stop the open evenings. Sell whole evenings to companies nearby.'});
  const go=()=>{const t=i.value.trim();if(t.length<3)return i.focus();sh.close();pursuitDo('redirect',t,'It\u2019s reading that. It says back what it understood first.',null,pid)};
  const sh=kSheet({title:title||'Change direction',sub:was?'It understood: '+was:'It says back what it understood, what stops and what starts. Nothing changes until you say yes.',
    actions:[kBtn('Send',go,{kind:'primary'})]},kField('What should it do instead?',i));
}
function pursuitHost(u){try{return new URL(u).hostname.replace(/^www\./,'')}catch(e){return u}}
/* What it found out before it acted, and later for a step: each question with its answer. */
/* What it studied, as somebody reads it: the one thing it says, the few findings that change something with their numbers drawn, then the
   subjects. The notes are whole and one press away. Reported as "the findings is all very verbatim, that should be the background": fifty
   pages of notes stood open one under the other, in the order they were asked. */
function pursuitSum(d){
  const k=d.id+'/'+((d.study||{}).done||0);if(PURSUIT.summed===k)return;PURSUIT.summed=k;
  pursuitApi('/'+encodeURIComponent(d.id)+'/do','POST',{action:'sum'}).catch(()=>{});
}
function pursuitAmounts(f){
  const u=f.unit||'',say=n=>u==='%'?n.toLocaleString()+'%':/^[$\u20ac\u00a3\u20b9]$/.test(u)?u+n.toLocaleString():n.toLocaleString()+(u?' '+u:'');
  return kAmounts(f.items.map(x=>({n:x.n,label:x.label,words:say(x.n)})),{title:f.title});
}
function pursuitPoint(x,by){
  const from=x.from.map(i=>by.get(i)).filter(Boolean),src=new Set(from.flatMap(q=>q.sources||[])).size;
  const c=kCard({title:x.title,sub:x.say},x.figure?pursuitAmounts(x.figure):null,x.so?kNote('So: '+x.so,'acc'):null,
    kBar({},kBtn(src?'Its notes and '+kCount(src,'source','sources'):'Its notes',()=>pursuitNotes(x.title,x.say,from),{size:'sm',kind:'quiet'})));
  c.dataset.point=x.from.join(',');return c;
}
function pursuitSubject(x,by){
  const qs=x.ids.map(i=>by.get(i)).filter(Boolean),r=kRow({lead:kMark('k_book','','sm'),title:x.name,sub:x.say||qs.slice(0,3).map(q=>q.title||q.q).join(', '),meta:[kChip(kCount(qs.length,'answer','answers'))],on:()=>{
    const s=kSheet({title:x.name,sub:x.say},kList(qs.map(q=>pursuitAnswerRow(q,()=>s.close()))));s.el.dataset.subject=x.name}});
  r.dataset.subject=x.name;return r;
}
/* one answer: what it is about and what it says, and its notes when pressed */
function pursuitAnswerRow(q,before){
  const r=kRow({title:q.title||q.q,sub:q.say||q.short||q.answer,meta:q.figure?[kChip('Has a picture')]:null,on:()=>{if(typeof before==='function')before();pursuitNotes(q.title||q.q,q.say,[q])}});
  r.dataset.answer=q.id;return r;
}
/* the notes themselves, whole: the numbers drawn, what was asked and why, what was written down, where it came from */
function pursuitNotes(title,say,qs){
  const many=qs.length>1,s=kSheet({title,sub:say},...qs.map(q=>{
    const body=kStack(q.figure?pursuitAmounts(q.figure):null,kDoc(q.notes||q.answer||''),(q.sources||[]).length?kLinks('From',q.sources.map(u=>kLink(pursuitHost(u),u))):null,kText('It asked: '+q.q+(q.why?' '+q.why:'')));
    return many?kFold(q.title||q.q,{open:q===qs[0]},body):body}));
  s.el.dataset.notes=qs.map(q=>q.id).join(',');
}
/* what was here before it studied: doors to it, at the end, because nobody opens this page to read those */
function pursuitHad(s){
  const ls=[...(s.goals||[]).map(g=>kInLink('Your goal \u201c'+g.title+'\u201d',()=>goalOpen(g.id)))],n=(s.known||[]).length;
  return ls.length||n?kFold('What Bento had already',{},n?kLines(s.known):null,ls.length?kLinks('',ls):null):null;
}
function pursuitStudy(d){
  const s=pursuitMind('research')||d.study||{questions:[]},v=s.sum||{},qs=s.questions||[],by=new Map(qs.map(q=>[q.id,q])),live=qs.filter(q=>q.state==='todo'||q.state==='doing'),done=qs.filter(q=>q.state==='done');
  if(!qs.length)return kStack(kText(d.state==='active'?'It works out what it must know first. That takes a few minutes.':'It hasn\u2019t studied anything yet.'),pursuitHad(s));
  if(v.waits&&!live.length)pursuitSum(d);                                 // some of it is only notes yet: put into words while they read
  const web=qs.filter(q=>q.where==='On the web').length,lost=(v.lost||[]).length,paper=s.file?pursuitFile({title:'What it studied',file:s.file},'All of it as one paper'):null;
  const say=['From '+kCount(qs.length,'question','questions'),web&&web<qs.length?web+' looked up on the web':'',lost?lost+' nobody could answer':''].filter(Boolean).join(', ')+'.';
  const top=kSec({title:v.headline||(done.length?'What it found so far':'It is finding out'),sub:v.headline?say:v.waits?say+' Bento is putting it into a few sentences.':say,actions:[paper].filter(Boolean)},
    live.length?kMeter((qs.length-live.length)/qs.length,'Finding out: '+(qs.length-live.length)+' of '+qs.length):null);
  top.dataset.study=v.headline?'said':'notes';
  const points=(v.points||[]).length?kGrid(290,...v.points.map(x=>pursuitPoint(x,by))):null;
  // before there is a summary, each answer is still one line and its notes are one press away
  const subj=(v.subjects||[]).length?kSec({title:'By subject',sub:'Press one for the answers, and an answer for its notes and sources.'},kList(v.subjects.map(x=>pursuitSubject(x,by)))):
    done.length?kSec({title:'The answers'},kList(done.slice(0,PURSUIT.more.study?99:6).map(pursuitAnswerRow)),done.length>6&&!PURSUIT.more.study?kBar({},kBtn('Show all '+done.length,()=>{PURSUIT.more.study=1;pursuitPaint()},{size:'sm'})):null):null;
  const open=live.length?kSec({title:'Finding out now'},kList(live.slice(0,4).map(q=>({lead:kMark(q.where==='On the web'?'globe':'team','','sm'),title:q.title||q.q,sub:q.why})))):null;
  const none=lost?kFold('What nobody could find out ('+lost+')',{},kList(v.lost.map(i=>by.get(i)).filter(Boolean).map(pursuitAnswerRow))):null;
  return kStack(top,points,open,subj,none,pursuitHad(s));
}
/* What waits for you: the exact thing, readable in full, and the two answers. */
/* everything that waits is shown, but its questions come one at a time: three open at once pushed
   what it did, does and does next off the first screen */
function pursuitAsks(d){
  const beside=new Set((d.missions||[]).flatMap(m=>m.asks||[]));             // a mission's own yes is beside that mission
  const every=(d.waiting||[]).filter(a=>a.kind!=='onward'&&!(beside.has(a.id)&&['action','step','unsure'].includes(a.kind))),first=every.filter(a=>a.first),brief=every.find(a=>a.kind==='brief');
  if(first.length)return [pursuitFirst(d,first)];
  const turn=every.find(a=>a.kind==='turn'&&(a.turn||{}).by==='you');         // what they just changed comes back first, and alone: a question may not matter after it
  if(turn)return [pursuitTurn(turn)];
  const all=every.filter(a=>a!==brief),q=all.filter(a=>a.kind==='question'),more=q.slice(1),open=PURSUIT.asks===d.id;
  const one=all.filter(a=>open||!more.includes(a)).map(a=>a.kind==='turn'?pursuitTurn(a):pursuitWaiting(a));
  if(brief&&d.clear&&d.clear.brief)one.unshift(pursuitBrief(d,brief));
  if(more.length&&!open)one.push(kBar({},kBtn(more.length===1?'It has one more question':'It has '+more.length+' more questions',()=>{PURSUIT.asks=d.id;pursuitPaint()},{kind:'quiet',size:'sm'})));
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
    catch(e){toast(e.message||String(e),{kind:'err'});pursuitPaint()}finally{PURSUIT.busy=false}};
  draw();
  const go=kBtn('That\u2019s it',send,{kind:'primary',icon:'check'});go.dataset.first='send';
  const you=kBtn('You choose, start now',()=>{Object.keys(had).forEach(k=>delete had[k]);send()},{kind:'quiet'});you.dataset.first='you';
  const c=kCard({title:'Before it starts',sub:'What you say here decides which way it goes. Leave one empty and Bento chooses, and says what it chose. Meanwhile it works on what doesn\u2019t need your answer.'},box,kBar({},go,you));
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
    catch(e){toast(e.message||String(e),{kind:'err'});pursuitPaint()}finally{PURSUIT.busy=false}};
  const yes=kBtn('Yes, do it that way',()=>say(true),{kind:'primary',icon:'check'});yes.dataset.ask='yes';
  const c=kCard({title:'How it would be done',sub:'It starts once you say yes. Nothing new is made before that.'},...pursuitHow(d,[
    (b.needs||[]).length?kSec({title:'What your yes adds'},kList(b.needs.map(x=>{const i=x.indexOf(': ');return i>0&&i<60?{title:x.slice(0,i),sub:x.slice(i+2)}:{title:x}}))):null,
    (b.connect||[]).length?kSec({title:'Not connected yet'},kLines(b.connect.map(x=>x.name+(x.for?': '+x.for:'')))):null]),
    kBar({},yes,(b.connect||[]).length?kBtn('Connect a service',()=>openApp('mcp')):null,kBtn('No, use what\u2019s here',()=>say(false),{kind:'quiet'})),
    kText('Want it another way? Write to it, and it thinks again.'));
  c.dataset.brief=d.id;return c;
}
/* the two answers in words, wherever it is asked */
function pursuitYesNo(kind){return {action:['Yes, do it','No'],step:['Yes, go ahead','Not this'],measure:['Yes, count that','No'],real:['Use real money','Stay on paper'],hold:['Yes, let it','Keep it on hold'],more:['Carry on now','Wait until tomorrow'],finish:['Yes, it\u2019s reached','Not yet'],app:['Yes, build it','Not now'],unsure:['Yes, it happened','No, it didn\u2019t']}[kind]||['Yes','No']}
function pursuitSay(a){
  return async(yes,text)=>{
    if(PURSUIT.busy)return;PURSUIT.busy=true;
    try{const d=await pursuitApi('/asks/'+encodeURIComponent(a.id),'POST',{yes,text});toast(yes===false?'Noted. It works around that.':a.kind==='action'?'\u2713 Doing it now.':a.kind==='hold'?'\u2713 Let go. It carries on.':a.kind==='app'?'\u2713 Building it. You can watch in this goal\u2019s chat.':'\u2713 Noted.');
      if(typeof briefLoad==='function')briefLoad();await pursuitDrawn(d)}
    catch(e){toast(e.message||String(e),{kind:'err'});pursuitPaint()}finally{PURSUIT.busy=false}};
}
/* the buttons that answer something ready to go: on its own card, and beside its mission in a list */
function pursuitYes(a,small){
  const say=pursuitSay(a),w=pursuitYesNo(a.kind),size=small?{size:'sm'}:{},yes=kBtn(w[0],()=>say(true),{kind:'primary',...size});yes.dataset.ask='yes';
  const read=a.body?kBtn('Read it',()=>{const sh=kSheet({title:a.title,sub:/^You allowed/.test(a.sub||'')?a.sub:'Exactly what goes out if you say yes.',actions:[a.allow?kBtn('Allow this kind\u2026',()=>{sh.close();pursuitAllow(a)},{kind:'quiet'}):null,kBtn(w[1],()=>{sh.close();say(false)}),kBtn(w[0],()=>{sh.close();say(true)},{kind:'primary'})].filter(Boolean)},kWords(a.body,true))},size):null;
  if(small)return [read||kBtn(w[1],()=>say(false),size),yes];              // the rest is in Read it, and on the mission's own page
  // the limit itself can go up, so the same question isn't back tomorrow
  const always=a.kind==='more'?kBtn('Stop asking me this',()=>say(true,'Yes, and stop asking me this'),{kind:'quiet'}):null;if(always)always.dataset.ask='always';
  // setting up used the day's AI: not counting it is theirs to choose, here where it bites
  const apart=a.kind==='more'&&a.setup?kBtn('Don\u2019t count setting up',()=>say(true,a.setup),{kind:'quiet'}):null;if(apart)apart.dataset.ask='setup';
  // exactly what a yes covers, for whoever wants to know before saying it
  const terms=a.terms?kBtn('What it allows',()=>{const sh=kSheet({title:a.title,sub:a.sub,actions:[kBtn(w[1],()=>{sh.close();say(false)}),kBtn(w[0],()=>{sh.close();say(true)},{kind:'primary'})]},kWords(a.terms,true))},{kind:'quiet'}):null;
  return [read,terms,a.allow?kBtn('Allow this kind\u2026',()=>pursuitAllow(a),{kind:'quiet'}):null,always,apart,kBtn(w[1],()=>say(false)),yes];
}
function pursuitAnswer(a){
  if(a.kind!=='question'&&a.kind!=='onward')return kBar({},...pursuitYes(a));
  const say=pursuitSay(a),i=kInput({label:'Your answer',placeholder:'Your answer',enter:v=>{if(v.trim()){kUsed(i);say(true,v.trim())}}});
  return kBar({},...(a.choices||[]).map(x=>kBtn(x,()=>say(true,x),{size:'sm'})),i,kBtn('Answer',()=>{if(!i.value.trim())return i.focus();const v=i.value.trim();kUsed(i);say(true,v)},{kind:'primary'}),a.kind==='onward'?null:kBtn('I\u2019d rather not say',()=>say(false),{kind:'quiet'}));
}
function pursuitWaiting(a){
  const ask=a.kind==='question'||a.kind==='onward',c=kAsk({title:a.title,sub:a.sub,...(ask?{tall:true}:{})},[...pursuitAnswer(a).childNodes]);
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
  const fr=d.free||{},open=d.state==='active'||d.state==='paused';
  return kStack(open?kCard({title:'Working without asking',sub:'Its limits hold either way, and what leaves this computer still asks you.'},
    kCheck(fr.words||'',!fr.asks,async x=>{if(x&&fr.gap&&!await osConfirm('Let its calculations run with your own access?',fr.words,{confirmText:'Let them run'}))return pursuitPaint();
      pursuitDo(x?'free':'ask','',x?'\u2713 It works inside its limits without asking.':'\u2713 It asks before each calculation.')})):null,
   kCard({title:'What it may do without asking',sub:al.length?'Inside your limits. Everything else that leaves this computer asks you.':'Nothing that leaves this computer yet. When it asks, press Allow this kind.'},
    al.length?kList(al.map(a=>({title:a.title,sub:(x=>x[0].toUpperCase()+x.slice(1))(a.words.replace(a.title+', ',''))+'. '+a.today+'.',meta:[kBtn('Take it back',()=>pursuitDo('disallow','','\u2713 It asks you first again.',{id:a.id}),{size:'sm'})]}))):null,
    money&&f.words?kBar({},kText('Money stops when '+f.words+' is '+Number(f.low).toLocaleString()+' or less.'),kBtn('Take the stop away',()=>pursuitDo('floor','','\u2713 Saved.'),{kind:'quiet',size:'sm'})):null,
    money&&!f.words&&ch.length?kGrid(180,kField('Stop spending when this',kSelect(ch.map((c,i)=>({value:String(i),label:c.words+' ('+Number(c.n).toLocaleString()+')'})),String(pick.i),x=>{pick.i=+x})),
      kField('Falls to',kInput({type:'number',value:pick.low,on:x=>{pick.low=x}}))):null,
    money&&!f.words&&ch.length?kBar({},kBtn('Set the stop',()=>pursuitDo('floor','','\u2713 Saved. It reads that number before it spends.',{read:ch[pick.i].read,path:ch[pick.i].path,low:pick.low}))):null,
    money&&!f.words&&!ch.length?kText('Once it has read your balance from a connected service, you can set where money stops.'):null));
}
/* what a step made, kept as a file by Bento: read here, on a phone too */
function pursuitFile(s,label){
  if(!s||!s.file)return null;
  return kBtn(label||'Read what it made',()=>pursuitRead(s),{kind:'quiet',size:'sm'});
}
async function pursuitRead(s){
  let t='';try{const r=await fetch(fileGetURL(s.file));if(!r.ok)throw 0;t=(await r.text()).replace(/^# .*\n+/,'')}catch(e){return toast('That file can\u2019t be read. It may have been moved.',{kind:'err'})}
  kSheet({title:s.title,sub:s.file.split('/').slice(-3).join('/'),wide:true,actions:[kBtn('Download',()=>fileDownload(s.file))]},kWords(t,true));
}
function pursuitCourse(d){
  if(d.now_n==null)return null;                                  // nothing counted yet: no empty chart
  const s=d.standing,r=x=>Math.round(x*10)/10;
  return kCourse({n:d.now_n,unit:d.unit,to:d.to_n,from:d.from_n,start:d.created_at,now:d.at,points:d.points,band:d.course||[],end:d.due?pursuitDay(d.due):'',
    words:[d.now_n==null?'Not counted yet.':(d.unit||'')+' now.'+(s.low!=null?' Expected '+(r(s.low)===r(s.high)?r(s.low):Math.floor(s.low)+' to '+Math.ceil(s.high))+' by today.':''),[d.now_src,d.now_ago].filter(Boolean).join(', ')]});
}
/* Every line it kept, newest first, all of them or one kind. One that was a decision opens: why, what it
   expected, what happened, and what it chose not to do. */
async function pursuitShow(k){
  PURSUIT.show=k;PURSUIT.shown=null;
  if(k)try{PURSUIT.shown=(await pursuitApi('/'+encodeURIComponent(PURSUIT.sel)+'/log?show='+k)).log}catch(e){PURSUIT.show=''}
  pursuitPaint();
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
/* Limits as a choice the person makes: how much of their AI a goal may use in a day, how often it may look, or no
   daily limit at all. For this goal, and when they say so for their other goals and the ones they start from now on.
   Reported as "the limits should be an option in the goals, I am getting the limits hit again and again". */
function pursuitLimitOpts(k,cur){
  const base={tokens_day:[[500000,'Small: 500,000 tokens a day'],[2000000,'Standard: 2 million tokens a day'],[10000000,'Large: 10 million tokens a day'],[0,'No daily limit']],
    looks_day:[[24,'24 times a day'],[96,'96 times a day'],[0,'No daily limit']]}[k];
  const o=base.map(([v,l])=>({value:String(v),label:l}));
  if(!base.some(([v])=>v===cur))o.unshift({value:String(cur),label:Number(cur).toLocaleString()+(k==='tokens_day'?' tokens a day':' times a day')});
  return o;
}
function pursuitLimitPick(lim,k,on){const s=kSelect(pursuitLimitOpts(k,lim[k]),String(lim[k]),v=>{lim[k]=+v;if(on)on()});s.dataset.limit=k;return s}
/* Go all in: one switch that takes the daily limit off, stops the cards and keeps it going until it is done (pursuitallin.py) */
function goalAllInCard(m,done){
  const a=m.allin||{},lack=a.without||[],st={open:false};
  const own=!a.on&&a.gap?kCheck('Let its code run with my own access',false,x=>{st.open=x}):null;
  if(own)own.dataset.allinopen='1';
  const go=kBtn(a.on?'Turn it off':'Go all in',async()=>{const d=await pursuitDo(a.on?'allin-off':'allin','',a.on?'\u2713 Off. Its limits are back, and it asks you again.':'\u2713 All in. It works until this is done.',a.on?{}:{open:st.open},m.id);
    if(d){if(done)done();goalLoad()}},{kind:a.on?'':'primary',icon:a.on?'':'zap'});
  go.dataset.allin=a.on?'off':'on';
  const c=kCard({title:a.on?(a.watching?'All in, and keeping watch':'All in'):a.title||'Go all in',sub:a.on?(a.watching?'It’s reached. Bento checks that it holds, and starts again if it slips.':'No daily limit and no stopping to ask, since '+a.since+'. Posts, messages and money still wait for you.'):a.words||''},
    own?kSec({title:'No sandbox on this computer',sub:a.gap},own):a.on&&a.gap?kText(a.open?'Its code runs with your own access, as you chose.':'Steps that need code are skipped, because this computer has no sandbox.'):null,
    lack.length?kSec({title:'It went on without',sub:'Each needs your yes, and nobody asked you. Turn all in off to be asked.'},kList(lack.slice(0,6).map(x=>({title:x.words,sub:x.why})))):null,kBar({},go));
  c.dataset.allincard=a.on?'on':'off';return c;
}
function goalAllIn(m){const sh=kSheet({title:m.title,actions:[kBtn('Close',()=>sh.close(),{kind:'quiet'})]},goalAllInCard(m,()=>sh.close()))}
function goalLimits(m){
  const lim={tokens_day:m.limits.tokens_day,looks_day:m.limits.looks_day},st={others:false,fresh:false},u=m.used||{};
  const save=kBtn('Save',async()=>{
    try{const d=await apiJSON('/api/limits/goals',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({limits:lim,goal:m.id,others:st.others,new:st.fresh})});
      sh.close();toast('\u2713 '+d.words);goalLoad()}catch(e){toast(e.message||String(e),{kind:'err'})}},{kind:'primary'});
  save.dataset.limit='save';
  const on=m.allin&&m.allin.on,open=m.state==='active'||m.state==='paused',held=m.holds||[],fr=m.free||{};
  if(on)save.hidden=true;
  const sh=kSheet({title:'Limits for this goal',sub:'Only you can change these.',actions:[kBtn(on?'Close':'Cancel',()=>sh.close(),{kind:'quiet'}),save]},
    open?goalAllInCard(m,()=>sh.close()):null,
    held.length?kSec({title:'On hold',sub:'It was asked for again and again, so Bento stopped it. Let go, it may ask you again.'},kList(held.map(h=>({title:h.words,sub:h.why,
      meta:[kBtn('Let it go',async()=>{const d=await pursuitDo('unhold','','\u2713 Let go.',{id:h.id},m.id);if(d){sh.close();goalLoad()}},{size:'sm'})]})))):null,
    ...(on?[]:[
    open&&fr.words?kCheck('Run its calculations without asking me',!fr.asks,async x=>{if(x&&fr.gap&&!await osConfirm('Let its calculations run with your own access?',fr.words,{confirmText:'Let them run'})){sh.close();return}
      await pursuitDo(x?'free':'ask','',x?'\u2713 It runs them without asking.':'\u2713 It asks before each one.',{},m.id);goalLoad()}):null,
    kField('AI a day',pursuitLimitPick(lim,'tokens_day'),Number(u.tokens||0).toLocaleString()+' tokens used today'),
    kField('How often Bento looks at it',pursuitLimitPick(lim,'looks_day'),(u.looks||0)+' today'),
    kCheck('Also for my other goals',false,x=>{st.others=x}),kCheck('And for goals I start from now on',false,x=>{st.fresh=x}),
    kText('With no daily limit a goal thinks as often as it needs to. Your AI plan\u2019s own limit still applies, and what it posts, sends or spends still asks you.')]));
}
function pursuitPlan(d){
  const v={},lim={...d.limits},num=k=>x=>{lim[k]=+x||0;v.limits=lim};
  const save=kBtn('Save',async()=>{if(!Object.keys(v).length)return toast('Nothing has changed');
    try{await pursuitApi('/'+encodeURIComponent(d.id),'PUT',v);toast('\u2713 Saved. It takes this into account now.');goalLoad()}catch(e){toast(e.message||String(e),{kind:'err'})}},{kind:'primary'});
  const u=d.used||{};
  return kStack(d.clear&&d.clear.brief&&d.clear.brief.agreed?kCard({title:'How it\u2019s done',sub:'What you agreed to.'},...pursuitHow(d)):null,
    d.clear&&((d.clear.settled||[]).length||(d.clear.asked||[]).length)?kCard({title:'What was settled first'},kList([...(d.clear.asked||[]).filter(x=>x.state!=='waiting').map(x=>({title:x.q,sub:x.answer||'Left to Bento'})),...(d.clear.settled||[]).map(x=>({title:x.about,sub:x.is+' ('+x.from+')'}))])):null,
    pursuitWays(d),pursuitMay(d),
    kCard({title:'How often it asks you',sub:'What leaves this computer asks every time, unless you allowed that kind above.'},kSelect(Object.entries(d.confirm_words||{}).map(([value,label])=>({value,label})),d.confirms,k=>pursuitDo('confirms',k,'\u2713 Saved.'))),
    kCard({title:'How it\u2019s counted'},kField('Where the number comes from',kInput({value:d.measure,max:200,placeholder:'Names on the class list, read from the sheet',on:x=>{v.measure=x}}))),
    kCard({title:'Limits, a day',sub:'Only you can change these.'},kGrid(150,
      kField('How often it looks',pursuitLimitPick(lim,'looks_day',()=>{v.limits=lim}),u.looks+' today'),
      kField('Posts and messages',kInput({type:'number',value:lim.sends_day,on:num('sends_day')}),u.sends+' today'),
      kField('AI',pursuitLimitPick(lim,'tokens_day',()=>{v.limits=lim}),Number(u.tokens||0).toLocaleString()+' tokens today'),
      kField('Minutes between looks',kInput({type:'number',value:lim.gap_min,on:num('gap_min')}))),
      pursuitSetupCheck(lim.setup_day!==0,u.setup,x=>{lim.setup_day=x?1:0;v.limits=lim}),
      kField('Open hours of what it acts on',kInput({value:d.hours_words==='any time'?'':d.hours_words,max:80,placeholder:'mon-fri 09:15-15:30',on:x=>{v.hours=x}}),'A market or a shop. It studies and plans at any hour, and only does what needs it open then.')),
    (d.connected||[]).length?kCard({title:'Connected services it may use',sub:'It can look by itself. Changing something asks, or keeps to what you allowed above.'},
      ...d.connected.map(n=>kCheck(n,(v.services||d.services||[]).includes(n),x=>{v.services=(v.services||d.services||[]).filter(y=>y!==n).concat(x?[n]:[])}))):null,
    kBar({},save,kBtn('Who does it, and what they may do',()=>jobStudio(d.flow,true)),
      d.state==='active'||d.state==='paused'?kBtn('Stop working on it',async()=>{if(await osConfirm('Stop working on \u201c'+d.title+'\u201d?','Its missions stop and Bento doesn\u2019t think about it by itself any more. The goal and all it learned stay.',{confirmText:'Stop'}))pursuitDo('end','','Stopped. The goal is yours to carry on.')},{kind:'quiet'}):null));
}
/* What it believes, and what the person says about it: theirs wins, and the results are still counted. */
async function pursuitBelief(body,said){
  try{PURSUIT.one=await pursuitApi('/'+encodeURIComponent(PURSUIT.sel)+'/belief','POST',body);toast(said);goalLoad();return true}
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
/* Asking it anything, and telling it things. An answer comes from its own record, with nothing in its hands: it changes nothing.
   The same question works in Chat, on a phone, in a terminal and from another AI app (mission_status). */
async function pursuitAskIt(q){
  if(PURSUIT.asking)return;
  const id=PURSUIT.sel;PURSUIT.asking=q;pursuitPaint();
  try{await pursuitApi('/'+encodeURIComponent(id)+'/ask','POST',{text:q})}catch(e){toast(e.message||String(e),{kind:'err'})}
  PURSUIT.asking='';if(id===PURSUIT.sel)await goalLoad();
}
function pursuitSide(d,open){
  const sent=()=>{const t=i.value.trim();if(!t){i.focus();return ''}kUsed(i);i.value='';return t};
  const ask=()=>{if(PURSUIT.asking)return;const t=sent();if(t)pursuitAskIt(t)};
  const tell=()=>{const t=sent();if(t)pursuitDo('say',t,(d.missions||[]).some(m=>m.standing.state==='working')?'\u2713 It hears that now, and so does whoever is working.':'\u2713 It hears that now.')};
  const turn=()=>{const t=i.value.trim();if(!t)return pursuitRedirect();sent();pursuitDo('redirect',t,'It\u2019s reading that. It says back what it understood first.')};
  const i=kInput({rows:2,label:'Ask it, or tell it something',placeholder:'Ask it, or tell it something',max:900}),turns=(d.talk||[]).slice().reverse();
  i.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();ask()}};
  const go=kBtn('Ask',ask,{kind:'primary',disabled:!!PURSUIT.asking});go.dataset.talk='ask';
  const tries=['What are you doing, and why?','What did you find out?','What could go wrong?'];
  return kStack(kCard({title:'Ask it anything'},turns.length||PURSUIT.asking?kTalk(turns,PURSUIT.asking):kStack(kText('Bento answers from what it did, found and thinks about this goal. Asking changes nothing.'),kBar({},...tries.map(t=>kBtn(t,()=>pursuitAskIt(t),{size:'sm'})))),
      i,kBar({},go,open?kBtn('Tell it',tell):null,open?kBtn('Change direction',turn,{kind:'quiet'}):null),kText('Or ask your agent in Chat, Telegram or WhatsApp.')));
}
