/* ================= Missions: what this machine does for you =================
   The app, and the way a mission is chosen wherever that happens: Missions itself, the wizard's
   last beat and setup's schedule step all draw `jobCatalogue`, so the screen that gets somebody
   their first mission and the one that gets them their fourth can't drift apart.

   Built from the kit and nothing else (00l-kit.js, docs/design/guidelines.md, tests/test_design_kit.py):
   text nodes only, no class but the kit's, no stylesheet of its own.

   Four tabs, one question each. Missions: what runs on its own, and what it last did. Flows: steps
   that run the same way every time (14f-flows.js). History: every run (14c-history.js). Shortcuts:
   things you start yourself (14g-shortcuts.js). There was a fifth, Edit, which listed the same
   missions a second time beside agents and runs. A mission opens in the Mission Studio
   (14d-missionstudio.js), which holds all of that; `openApp('fabric')` and an old `build` tab land
   there (jobOldTab).

   The first question about a new mission is WHO IS ASKING. The persona is a filter over one
   catalogue (theirs first, then the rest), never a subset.

   Everything here is said as it is: a delivery this machine can't do is greyed with the sentence
   that fixes it, and what a mission may read, fetch and do is printed before it exists.
   Faces. GUI: this. SUI: identical. TUI: `bento job`.

   `var`, not `let`: this file is part of one script and 14-docs-setup calls jobStep() early. */
var JOBS={recipes:[],personas:[],persona:'',deliveries:[],installed:[],summary:null,ready:null,accounts:{},pick:'',busy:false,tab:'run',hist:null,histShow:'all',view:'',
  aiDraft:null,want:null,ask:'',drafting:false,draftErr:'',tasks:null,seq:0};
var JOB_TABS=['run','flows','history','routines'];
var JOB_TAB_NAMES={run:'Missions',flows:'Flows',history:'History',routines:'Shortcuts'};
/* What each tab is, in the one line under its title. */
var JOB_TAB_WORDS={
  run:'Your goals send missions out to get things done. Others you keep running yourself.',
  flows:'Steps that run the same way every time, with no AI deciding. A mission can play one.',
  history:'Every time something ran without you.',
  routines:'A few actions you start with one click or a hot corner. Nothing here runs on its own.'};
var JOB_TINT='#0f766e';
/* a recipe's picture, from the shared icons */
var JOB_ICON={'morning-brief':'sun','folder-watch':'folder','page-watch':'globe','week-log':'clock','competitor-watch':'k_target','news-watch':'k_megaphone',
  'investor-update':'k_graph','standup':'k_chat','nightly-review':'k_git','test-guard':'check','dependency-watch':'k_puzzle','client-inbox':'inbox','client-report':'k_book',
  'inbox-triage':'inbox','meeting-prep':'team','week-ahead':'clock','follow-ups':'message','social-account':'k_camera','portal-fetch':'download','login-watch':'lock','replay-recording':'refresh'};

function jobSetTab(id){JOBS.tab=JOB_TABS.includes(id)?id:'run';if(typeof watchNote==='function')watchNote('view','jobs',JOBS.tab);refreshApp('jobs')}

async function jobsLoad(){
  try{const d=await (await fetch('/api/jobs')).json();
    JOBS.recipes=d.recipes||[];JOBS.personas=d.personas||[];JOBS.persona=d.persona||'';
    JOBS.deliveries=d.deliveries||[];JOBS.installed=d.installed||[];JOBS.summary=d.summary||null;JOBS.ready=d.ready||null;JOBS.accounts=d.accounts||{};
  }catch(e){JOBS.recipes=[];}
  return JOBS;
}

/* ---- shared by Missions, the wizard and setup ------------------------------------------- */
/* Can a mission run here at all? Said before the button, with its door, never in a failed run. */
function jobReady(){
  const r=JOBS.ready;if(!r||r.ok)return null;
  const n=kNote('Missions can\u2019t run here yet. '+r.note+' '+r.fix,'warn');
  return kStack(n,kBar({},kBtn('Open AI providers',()=>placeSettings('ai')(),{icon:'sliders'})));
}

/* Who is asking. The choice is saved per person and the server re-orders the catalogue. */
function jobPersonas(repaint){
  return kSeg(JOBS.personas.map(p=>({value:p.id,label:p.label})),JOBS.persona,async id=>{
    if(JOBS.busy)return;JOBS.busy=true;
    try{
      const d=await apiJSON('/api/jobs/persona',{method:'PUT',headers:{'Content-Type':'application/json'},
        body:JSON.stringify({persona:id===JOBS.persona?'':id})});
      JOBS.persona=d.persona||'';JOBS.recipes=d.recipes||JOBS.recipes;JOBS.pick='';
      if(typeof cfg!=='undefined'&&cfg)cfg.persona=JOBS.persona;
      if(typeof homeRender==='function')homeRender();
      repaint();
    }catch(e){toast(e.message||'could not save that',{kind:'err'})}
    finally{JOBS.busy=false}
  });
}

/* The catalogue. An account a mission can't run without leaves its card there with the sentence
   that fixes it, and the card is the door. */
function jobCards(repaint){
  const missing=r=>(r.wants||[]).filter(a=>!((JOBS.accounts||{})[a]||{}).ready);
  const card=r=>{
    const miss=missing(r),why=miss.map(a=>((JOBS.accounts||{})[a]||{}).detail||('needs a '+a+' account')).join(' ');
    return kCard({on:()=>{if(miss.length)return placeSettings('accounts')();JOBS.pick=r.id;repaint(true)},
      mark:{icon:JOB_ICON[r.id]||'zap',tint:JOB_TINT},title:r.title,body:r.blurb,label:r.title,
      foot:miss.length?[kChip('Needs an account','warn')]:null},miss.length?kLines([why]):null);
  };
  const who=JOBS.personas.find(x=>x.id===JOBS.persona);
  if(!who||who.id==='everyone')return kGrid(240,...JOBS.recipes.map(card));
  const mine=JOBS.recipes.filter(r=>(r.for||[]).includes(who.id)),rest=JOBS.recipes.filter(r=>!(r.for||[]).includes(who.id));
  return kStack(kSec({title:'For a '+who.label.toLowerCase()},kGrid(240,...mine.map(card))),kSec({title:'For anyone'},kGrid(240,...rest.map(card))));
}

/* One mission being set up: its two or three questions on the left, what you're agreeing to on the
   right, recounted as you answer. The consent and the save are one computation on the server. */
function jobForm(r,after,back){
  // the answers so far are kept while this recipe is open: the page is drawn again under whoever is answering
  if(!JOBS.answers||JOBS.answers.id!==r.id)JOBS.answers={id:r.id,a:null};
  const a=JOBS.answers.a||{};if(!JOBS.answers.a)r.needs.forEach(n=>{a[n.key]=n.key==='deliver'?'report':String(n.default||(n.kind==='time'?'08:00':n.kind==='day'?'friday':n.kind==='minutes'?'60':n.kind==='choice'?((n.choices||[])[0]||[''])[0]:''))});
  JOBS.answers.a=a;
  const w=JOBS.want;if(w&&w.recipe===r.id&&!w.used){w.used=true;Object.keys(w.answers||{}).forEach(k=>{a[k]=w.answers[k]})}
  const agree=kStack(kText('Reading what it would be allowed to do\u2026'));
  let t=0,seq=0;
  const again=()=>{clearTimeout(t);t=setTimeout(async()=>{const me=++seq;const got=await jobConsent(r,a);if(me===seq)agree.replaceChildren(...got)},260)};
  const field=n=>{
    const set=v=>{a[n.key]=String(v).trim();again()};
    if(n.key==='deliver')return kStack(kKids(kEl('span','k-label'),[n.label]),jobDeliver(a,again));
    let c;
    if(n.kind==='choice'&&(n.choices||[]).length)c=kSelect(n.choices.map(x=>({value:x[0],label:x[1]})),a[n.key],set);
    else if(n.kind==='day')c=kSelect(WEEKDAY_NAMES.map(d=>({value:d.toLowerCase(),label:d})),a[n.key],set);
    else if(n.kind==='lines')c=kInput({rows:3,value:a[n.key],placeholder:n.placeholder,on:set});
    else c=kInput({type:n.kind==='time'?'time':n.kind==='minutes'?'number':'text',value:a[n.key],placeholder:n.placeholder,on:set});
    if(n.kind==='minutes'){c.min=5;c.step=5}
    c.spellcheck=false;c.autocomplete='off';
    return kField(n.kind==='minutes'?n.label+' (minutes)':n.label,c,n.help);
  };
  const go=kBtn('Set it up',async()=>{
    if(JOBS.busy)return;JOBS.busy=true;go.disabled=true;
    try{
      const res=await apiJSON('/api/jobs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({recipe:r.id,answers:a})});
      JOBS.want=null;JOBS.answers=null;await jobsLoad();after(res);
    }catch(e){agree.replaceChildren(kNote(e.message||String(e),'err'))}
    finally{JOBS.busy=false;go.disabled=false}
  },{kind:'primary',icon:'check'});
  again();
  return kStack(
    kHead({back:{label:'All missions to start from',on:back},title:r.title,sub:r.worth||r.blurb,mark:{icon:JOB_ICON[r.id]||'zap'},tint:JOB_TINT}),
    kSplit('1fr',kSec({title:'A few questions'},kCard({},r.needs.map(field),kBar({},go))),
      kSec({title:'What you\u2019re agreeing to',sub:'It can do this and nothing else. You can change or stop it any time.'},kCard({sunk:true},agree))));
}

/* Every way out, always: one that isn't set up is shown with the sentence that would fix it. */
function jobDeliver(a,again){
  const box=kStack();
  const draw=()=>box.replaceChildren(kChoices(JOBS.deliveries.map(d=>({value:d.id,title:d.label,sub:d.detail})),a.deliver,v=>{
    const d=JOBS.deliveries.find(x=>x.id===v);
    if(d&&!d.ready)return toast(d.detail,{kind:'warn'});
    a.deliver=v;draw();again()},200));
  draw();return box;
}

async function jobConsent(r,a){
  let d;
  try{d=await (await fetch('/api/jobs/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({recipe:r.id,answers:a})})).json()}
  catch(e){return [kText('Could not read what it would be allowed to do.')]}
  if(d.error)return [r.needs.some(n=>!n.optional&&!String(a[n.key]||'').trim())
    ?kText('Answer the questions and you\u2019ll read here exactly what it may do.'):kNote(d.error,'warn')];
  const steps=[];
  (d.triggers||[]).forEach(t=>{const c=t.config||{};
    if(t.kind==='cron'&&c.type==='daily')steps.push('Runs every day at '+c.at);
    else if(t.kind==='cron'&&c.type==='weekly')steps.push('Runs every '+WEEKDAY_NAMES[+c.day||0]+' at '+c.at);
    else if(t.kind==='cron'&&c.type==='interval')steps.push('Runs every '+c.minutes+' minutes');
    else if(t.kind==='os_event')steps.push('Runs when something changes in that folder')});
  (d.reads||[]).forEach(p=>steps.push('Reads '+p+' and nothing else'));
  const net=d.net||[];
  if(net[0]==='*')steps.push('May read the open web');
  else if(net.length)steps.push('May fetch '+net.slice(0,3).join(', ')+(net.length>3?' and '+(net.length-3)+' more':'')+' and nothing else');
  const signin=h=>kInLink('sign in to '+h,()=>sitesSignIn(h),'Opens it in the Web window');
  const out=[];
  // signed-in sites: what it may do there, the site's own warning, and whether you're signed in
  (d.sites||[]).forEach(s=>{const l=kEl('div','',s.words.charAt(0).toUpperCase()+s.words.slice(1)+(s.signed_in?'. You\u2019re signed in.':'. '));if(!s.signed_in)l.append(signin(s.site));
    steps.push(l);if(s.warn)out.push(kNote(s.warn,'warn'))});
  (d.recordings||[]).forEach(x=>{const l=kEl('div','',x.words.charAt(0).toUpperCase()+x.words.slice(1)+'. ');Object.keys(x.signed_in||{}).filter(h=>!x.signed_in[h]).forEach(h=>l.append(signin(h),' '));
    steps.push(l);if(x.warn)out.push(kNote(x.warn,'warn'))});
  steps.push('Delivers: '+((d.delivery||{}).label||'to Reports'),kCount((d.grants||[]).length,'permission','permissions')+', all of them yours to take back');
  return [kLines(steps),...out];
}

/* Choosing and setting one up, for any host. `after(res)` is what that surface does with it. */
function jobCatalogue(host,after){
  const paint=top=>{
    const r=jobPicked();
    host.replaceChildren(...(r?[jobForm(r,after,()=>{JOBS.answers=null;JOBS.pick='';JOBS.want=null;paint(true)})]
      :[jobReady(),kSec({title:'Start from one that\u2019s ready',sub:'Say who you are and the list opens on yours.'},jobPersonas(paint),jobCards(paint))].filter(Boolean)));
    if(top){const sc=host.closest('.k:not(.k-inline)');if(sc)sc.scrollTop=0;else host.scrollIntoView({block:'nearest'})}
  };
  paint();
}
/* the recipe that's open: the one picked, or the one a recording's Schedule… button came with */
function jobPicked(){
  // Kept a few seconds, never used once and dropped: opening Missions paints it twice, and the
  // second paint emptied the form the first had just opened.
  if(JOBS.want&&JOBS.want.at&&Date.now()-JOBS.want.at>4000&&JOBS.pick!==JOBS.want.recipe)JOBS.want=null;
  if(JOBS.want){JOBS.want.at=JOBS.want.at||Date.now();JOBS.pick=JOBS.want.recipe}
  return JOBS.pick?JOBS.recipes.find(x=>x.id===JOBS.pick):null;
}

/* ---- the wizard's last beat ----
   Offered once the setup report is on screen, and never compulsory: a first run that won't let you
   past it is one people click through without reading. */
async function jobStep(container,onDone){
  await jobsLoad();
  if(!JOBS.recipes.length){onDone();return}
  const box=kInline(),slot=kEl('div','k-stack');
  box.append(kSec({title:'Last thing: what should I do for you every day?',sub:'Pick a mission. I do it from now on without being asked, inside exactly the permissions it prints.'}),
    slot,kBar({},kBtn('Not now, take me in',onDone,{kind:'quiet'})));
  container.append(box);
  jobCatalogue(slot,res=>slot.replaceChildren(jobDone(res,onDone)));
  container.scrollTop=container.scrollHeight;
}

/* The payoff. Run it now is the important button: a schedule nobody has seen fire is a promise. */
function jobDone(res,onDone){
  const run=kBtn('Run it now, so I can see it work',async()=>{
    run.disabled=true;
    try{
      const d=await apiJSON('/api/jobs/'+encodeURIComponent(res.flow.name)+'/run',{method:'POST'});
      onDone();
      if(typeof fgWatch==='function')fgWatch(d.run_id);else openApp('jobs');
    }catch(e){toast(e.message||'could not start it',{kind:'err'});run.disabled=false}
  },{kind:'primary',icon:'zap'});
  return kCard({mark:{icon:'check',tint:'#16a34a'},title:res.flow.name+' is set up',sub:'Runs '+(res.next||'when you say so')+'. Delivers '+((res.delivery||{}).label||'to Reports')+'.'},
    res.substituted?kNote(res.substituted,'warn'):null,kBar({},run,kBtn('Take me in',onDone)));
}

/* ---- the app ---------------------------------------------------------------------------- */
function jobAgo(ts){
  if(!ts)return '';
  const s=Math.max(0,Date.now()/1000-ts);
  if(s<90)return 'just now';
  if(s<5400)return Math.round(s/60)+' min ago';
  if(s<129600)return Math.round(s/3600)+' h ago';
  return Math.round(s/86400)+' d ago';
}

function jobPage(){return JOBS.view==='studio'&&JOBS.tab==='run'?{wide:true}:{}}
/* the title, the tabs and the one line about the tab you're on; `action` is its one primary button */
function jobTop(action){
  return [kHead({title:'Missions',sub:JOB_TAB_WORDS[JOBS.tab]||'',actions:action?[action]:null}),
    kTabs(JOB_TABS.map(id=>({id,label:JOB_TAB_NAMES[id],n:id==='run'&&JOBS.installed.length?JOBS.installed.length:null})),JOBS.tab,jobSetTab)];
}
/* An old door: the Edit tab (openApp('fabric')), its Agents and its Runs, and Schedule. Each lands on
   the place that now holds it. */
function jobOldTab(){
  if(JOBS.tab==='schedule')JOBS.tab='run';
  if(JOBS.tab!=='build')return;
  const sub=typeof fabTab!=='undefined'?fabTab:'';
  JOBS.tab=sub==='runs'?'history':'run';
  if(sub==='agents')setTimeout(()=>placeSettings('agent')(),0);
  if(typeof fabTab!=='undefined')fabTab='flows';
  if(typeof FLOW_FOCUS!=='undefined'&&FLOW_FOCUS){MSTUDIO.sel=FLOW_FOCUS;MSTUDIO.pick='';JOBS.view='studio';FLOW_FOCUS=''}
}
/* the app's root, kept across repaints so a repaint keeps its scroll; `kids` replaces what's in it */
function jobPaint(body,...kids){
  if(kHeld('jobs',()=>{if(body.isConnected)refreshApp('jobs')}))return;
  body.style.cssText='padding:0;height:100%';
  let root=body.querySelector(':scope > .k');
  if(!root){root=kRoot();body.replaceChildren(root)}
  const key=JOBS.tab+'/'+(JOBS.tab==='run'?JOBS.view+'/'+(JOBS.view==='studio'?MSTUDIO.sel:JOBS.view==='mission'?GMISSION.id:JOBS.pick):''),same=root.dataset.at===key,sc=root.scrollTop;
  root.dataset.at=key;const back=same?kKeep(root):null;
  root.replaceChildren(kPage(jobPage(),...kids.flat(9).filter(Boolean)));
  if(back)back();
  root.scrollTop=same?sc:0;
}
async function renderJobs(body,w){
  jobOldTab();
  if(JOBS.tab==='history')return renderJobHistory(body);
  if(JOBS.tab==='routines')return renderJobShortcuts(body);
  if(JOBS.tab==='flows')return renderFlows(body);
  const seq=++JOBS.seq;
  if(!body.querySelector(':scope > .k'))jobPaint(body,jobTop(),kText('Reading\u2026'));
  await Promise.all([jobsLoad(),pursuitLoad()]);
  if(seq!==JOBS.seq||JOBS.tab!=='run')return;
  /* Two views, never one long page: what exists, and adding one. Somebody arriving to set one up (a
     recipe picked elsewhere, a draft, a recording's Schedule…) lands on New mission, and so does
     somebody with none. */
  if(JOBS.pick||JOBS.aiDraft||JOBS.want)JOBS.view='new';
  else if(!JOBS.view)JOBS.view=JOBS.installed.length||pursuitRows().rows.length?'list':'new';
  if(JOBS.view==='mission')return missionRender(body,w);
  if(JOBS.view==='new')return jobNewView(body);
  if(JOBS.view==='studio')return msRender(body);
  try{JOBS.tasks=(await apiJSON('/api/tasks')).tasks||[]}catch(e){JOBS.tasks=[]}
  if(seq!==JOBS.seq||JOBS.tab!=='run'||JOBS.view!=='list')return;
  jobListView(body);
}
function jobGo(view){JOBS.view=view;JOBS.answers=null;JOBS.pick='';JOBS.want=null;if(view!=='new')JOBS.aiDraft=null;refreshApp('jobs')}

/* Your missions, then your agent on a schedule: one list, one word (docs/design/blocks.md) */
function jobRows(){return coScope('jobs',JOBS.installed,j=>j.company||'',j=>j.waiting&&!pursuitOf(j.name),()=>refreshApp('jobs'))}
function pursuitRows(){return coScope('jobs',(PURSUIT.d||{}).pursuits||[],p=>p.company||'',p=>(p.waiting||[]).length,()=>refreshApp('jobs'))}
/* the missions your goals sent out, for the company that's in front */
function goalMissionRows(){const ok=new Set(pursuitRows().rows.map(p=>p.id));return ((PURSUIT.d||{}).missions||[]).filter(m=>ok.has(m.pid))}
function jobListView(body){
  const ps=pursuitRows(),mine=goalMissionRows(),open=ps.rows.filter(p=>['active','paused'].includes(p.state));
  const quiet=open.filter(p=>!mine.some(m=>m.pid===p.id)&&p.state!=='paused'),idle=open.filter(p=>p.state==='paused'&&!mine.some(m=>m.pid===p.id));
  // each goal is a heading that opens it, with how far it is, and its missions stand under it: whose a mission is is never a guess,
  // and two goals that sent out a mission of the same name are told apart. The goal that waits for you comes first
  const order=[...new Set(mine.map(m=>m.pid))].map(id=>open.find(p=>p.id===id)).filter(Boolean),has=order.concat(quiet);
  const head=p=>{const far=(p.far||{}).words||'',st=(p.status||{}).title||'',n=mine.filter(m=>m.pid===p.id).length;
    const h=kRow({lead:kMark('k_target',GOAL_TINTS[1],'sm'),title:p.title,sub:[far,n?'':p.next&&p.next.title?'Next: '+p.next.title:(p.status||{}).line||''].filter(Boolean).join(' \u00b7 '),
      meta:[kChip(p.state==='paused'?'Paused':st||'Nothing out',(p.waiting||[]).length?'warn':'')],on:()=>pursuitOpen(p.id),acts:null});h.dataset.goalHead=p.id;h.setAttribute('aria-label','Open the goal '+p.title);return h};
  const groups=has.map(p=>{const ms=mine.filter(m=>m.pid===p.id),c=kNest(head(p),ms.map(m=>missionRow(m,p,'list')),p.state==='paused'?'':'No mission is out for it this minute.');c.dataset.goalGroup=p.id;return c});
  // a paused goal is a goal, not a mission: said in a line with the way to it
  const sec=groups.length||idle.length?kSec({title:'For your goals',sub:'Each goal, and the missions it has sent out. The goal decides what they do next.'},...(groups.length?groups:[kText('No mission is out for a goal right now.')]),
    idle.length?kLinks(idle.length===1?'Paused goal:':'Paused goals:',idle.map(p=>kInLink(p.title,()=>pursuitOpen(p.id),'Open this goal'))):null):null;if(sec)sec.dataset.missions='goals';
  jobPaint(body,jobListHead(),
    jobReady(),
    ps.bar||jobRows().bar,
    sec,
    jobGroups(jobRows().rows.filter(j=>!pursuitOf(j.name))),
    jobSchedules(JOBS.tasks||[]));
}
/* The page opens with how things stand and who is on them: a room for each mission, whoever works on it inside,
   lit while it runs. The week's runs are facts under it, not a row of counters. */
function jobShortName(j){const t=j.title||j.name;return j.kind==='desk'?t.split(':')[0]:t}
var JOB_ROOM_TINTS=['#c2410c','#0f766e','#6d5bd0','#1d4ed8','#be185d','#4d7c0f'];
function jobListHead(){
  const s=JOBS.summary||{},all=jobRows().rows.filter(j=>!pursuitOf(j.name)),sent=goalMissionRows(),busy=sent.filter(m=>m.standing.state==='working');
  const goals=pursuitRows().rows.filter(p=>['active','paused'].includes(p.state)),asking=goals.filter(p=>(p.waiting||[]).length).length;
  const wait=all.filter(j=>j.waiting).length+asking,run=all.filter(j=>j.running),on=all.filter(j=>j.enabled);
  const next=on.filter(j=>j.next_run).sort((a,b)=>a.next_run-b.next_run)[0],n=k=>kNumWord(k),many=k=>k===1?' mission':' missions',low=x=>x.charAt(0).toLowerCase()+x.slice(1);
  const own=run.length||on.length,ownSay=run.length?low(n(run.length))+' running on '+(run.length===1?'its':'their')+' own':on.length?low(n(on.length))+' on '+(on.length===1?'its':'their')+' own':'';
  const say=wait?n(wait)+(wait===1?' thing waits':' things wait')+' for your answer.'
    :busy.length?n(busy.length)+' at work for your goals'+(ownSay?', '+ownSay:'')+'.'
    :run.length===1?(run[0].title||run[0].name)+' is running now.':run.length?n(run.length)+many(run.length)+' are running now.'
    :on.length?n(on.length)+many(on.length)+(on.length===1?' is':' are')+' on.':goals.length?'Nothing is out for your goals right now.':all.length?'Every mission is switched off.':'Give Bento a job of its own.';
  const mine=all.filter(j=>j.company_open),show=[...run,...on,...mine.filter(j=>j.kind!=='desk'),...mine,...all].filter((j,i,l)=>l.indexOf(j)===i&&(j.people||[]).length).slice(0,6);
  const rooms=show.map((j,i)=>({name:jobShortName(j),tint:JOB_ROOM_TINTS[i%6],people:j.people.map(p=>({src:avatarSrc(p),busy:j.running}))}));
  return [kHead({say:true,eyebrow:'Missions',title:say,
      sub:next&&!run.length?'Next is '+(next.title||next.name)+', '+jobHistWhen(next.next_run)+'.':JOB_TAB_WORDS.run,
      pic:rooms.length&&!sent.length?kRooms(rooms):null,
      actions:[kBtn('New mission',()=>jobGo('new'),{kind:'primary',icon:'plus'})],
      facts:s.runs_7d?[kBtn(kCount(s.runs_7d,'run','runs')+' this week',()=>jobSetTab('history'),{size:'sm',kind:'quiet'}),
        s.failed_7d?kBtn(s.failed_7d+' failed',()=>{JOBS.histShow='failed';jobSetTab('history')},{size:'sm',kind:'quiet',icon:'k_alert'}):null].filter(Boolean):null}),
    kTabs(JOB_TABS.map(id=>({id,label:JOB_TAB_NAMES[id],n:id==='run'&&all.length+sent.length?all.length+sent.length:null})),JOBS.tab,jobSetTab)];
}
/* Yours, on their own time. Each can feed a goal. Grouped by the company each belongs to (company.of_flow), the open one first. */
function jobGroups(rows){
  if(!rows.length&&pursuitRows().rows.length)return null;
  if(!rows.length)return kEmpty({icon:'zap',title:'No missions yet',body:'Describe one in a sentence, or start from one that\u2019s ready.',action:kBtn('Add your first',()=>jobGo('new'))});
  const named=[...new Set(rows.map(j=>j.company||''))];
  const list=l=>kList(l.map(jobRow)),sub='Jobs you keep running. Each can join a goal whenever you like.';
  if(named.length<2&&!named[0])return kSec({title:'On their own',sub},list(rows));
  const rank=c=>!c?2:(rows.find(j=>j.company===c&&j.company_open)?0:1);
  named.sort((a,b)=>rank(a)-rank(b)||a.localeCompare(b));
  return kSec({title:'On their own',sub},...named.map(c=>{const mine=rows.filter(j=>(j.company||'')===c),open=c&&mine.some(j=>j.company_open);
    return kStack(kText((c||'Not in a company')+(open?', open now':''),true),list(mine))}));
}
function jobState(j){
  const st=(j.last||{}).status||'';
  if(j.waiting)return kChip('Waiting for you','warn');
  if(j.running)return kChip('Running','acc',true);
  if(!j.enabled)return kChip('Off');
  if(st&&!['ok','parked','running'].includes(st))return kChip('Last run failed','err');
  return kChip('On','ok');
}
function jobRow(j){
  const last=j.last||{},g=((PURSUIT.d||{}).joins||{})[j.name],said=last.status?(last.said||'Ran with nothing to say.'):'Hasn\u2019t run yet.';
  const r=kRow({on:()=>jobStudio(j.name),lead:kMark(JOB_ICON[j.recipe]||(j.kind==='desk'?'team':'zap'),j.enabled?JOB_TINT:'#64748b','sm'),title:j.title||j.name,
    sub:[j.enabled?'Next: '+j.next:'Switched off',g?'Feeds \u201c'+g.title+'\u201d':'',said.length>120?said.slice(0,118).replace(/\s\S*$/,'')+'\u2026':said].filter(Boolean).join('. '),
    meta:[(j.people||[]).length?kFaces(j.people.map(p=>avatarSrc(p)),3):null,last.at?jobAgo(last.at):null,jobState(j)].filter(Boolean),
    acts:j.kind==='desk'?null:[kBtn(g?'Its goal':'Join a goal',()=>missionJoin(j.name,j.title||j.name),{size:'sm',kind:g?'quiet':''})]});
  r.dataset.job=j.name;return r;
}

/* Your agent on a schedule: a mission whose whole team is your agent (`tasks` with no mission; a
   mission's own schedule is on the mission). */
function jobSchedules(tasks){
  const st={ok:'Done',failed:'Failed',skipped:'Skipped',running:'Running',stopped:'Stopped',waiting:'Waiting for you',partial:'Partly done'};
  const tone={ok:'ok',failed:'err',waiting:'warn',partial:'warn'};
  const rows=tasks.filter(t=>!t.flow).map(t=>{
    const when=(t.words||'')+(t.enabled?(t.next_run?', next '+jobHistWhen(t.next_run):''):', paused');
    const r=kRow({lead:kMark(t.remind?'bell':'clock',t.enabled?JOB_TINT:'#64748b','sm'),title:t.title||jobShort(t.prompt),
      sub:when+(t.app_name?'. For '+t.app_name:t.app_gone?'. For an app that was deleted':''),
      meta:[t.last_status?kChip(st[t.last_status]||t.last_status,tone[t.last_status]):null,
        t.trigger?null:kBtn('Change',()=>jobScheduleSheet(t),{size:'sm'}),kBtn('Runs',()=>jobHistoryFor({task_id:t.id}),{size:'sm'}),
        t.app_name?kBtn('Open app',()=>taskOpenApp(t.app_id),{size:'sm'}):null,
        kBtn(t.enabled?'Pause':'Resume',()=>toggleTask(t.id,!t.enabled),{size:'sm'}),
        kBtn('Delete',async()=>{if(await osConfirm('Delete this schedule?',jobShort(t.prompt),{danger:true,confirmText:'Delete'}))delTask(t.id)},{size:'sm',kind:'quiet'})].filter(Boolean)});
    r.title=t.prompt;return r});
  return kSec({title:'Your agent, on a schedule',sub:'It runs with nobody watching: reading goes ahead, and anything that changes something waits for you in the Brief.',
    actions:[kBtn('Add one',()=>jobScheduleSheet(),{icon:'plus',size:'sm'})]},
    rows.length?kList(rows):kCard({sunk:true},kText('Nothing yet. Ask in chat, like \u201cevery morning at 8, summarise my unread mail\u201d, or add one here.')));
}
function jobShort(t){t=String(t||'').replace(/\s+/g,' ').trim();const s=t.split(/(?<=[.!?])\s/)[0];return s.length>90?s.slice(0,88).replace(/\s\S*$/,'')+'\u2026':s}
function jobDay(ms){const d=new Date(ms);return new Date(d-d.getTimezoneOffset()*6e4).toISOString().slice(0,10)}
/* a new one, or `t` at another time */
function jobScheduleSheet(t){
  const f={remind:t?!!t.remind:false,prompt:t?t.remind||t.prompt:'',type:t?t.schedule_type:'daily',at:(t&&t.at_time)||'08:00',
    mins:String(t&&t.interval_seconds?Math.round(t.interval_seconds/60):60),day:String(t&&t.weekday>=0?t.weekday:0),on:jobDay(t&&t.schedule_type==='once'?t.next_run*1000:Date.now()+864e5)},when=kStack(),what=kStack(),kind=kStack();
  const draw=()=>{when.replaceChildren(...(f.type==='interval'?[kField('Minutes between runs',kInput({type:'number',value:f.mins,on:v=>{f.mins=v}}))]
    :f.type==='once'?[kField('On',kInput({type:'date',value:f.on,on:v=>{f.on=v}})),kField('At',kInput({type:'time',value:f.at,on:v=>{f.at=v}}))]
    :[...(f.type==='weekly'?[kField('On',kSelect(['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'].map((x,i)=>({value:String(i),label:x})),f.day,v=>{f.day=v}))]:[]),
      kField('At',kInput({type:'time',value:f.at,on:v=>{f.at=v}}))]));
    if(!t)kind.replaceChildren(kSeg([{value:'job',label:'A job'},{value:'remind',label:'A reminder'}],f.remind?'remind':'job',v=>{f.remind=v==='remind';draw()}));
    what.replaceChildren(kField(f.remind?'Remind me to':'What to do',kInput({rows:f.remind?1:3,value:f.prompt,max:f.remind?160:4000,
      placeholder:f.remind?'Log my miles':'Check the backups and tell me if one is missing',on:v=>{f.prompt=v}}),f.remind?'It goes to your phone as it is. No AI runs.':''))};
  draw();
  const sh=kSheet({title:t?'Change this':'Your agent, on a schedule',sub:t?'':'A reminder for you, or a job for your agent.',actions:[kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),kBtn(t?'Save':'Add it',async()=>{
    if(!f.prompt.trim())return toast(f.remind?'Say what to remind you of':'Say what it should do',{kind:'warn'});
    const b={prompt:f.prompt.trim(),schedule_type:f.type};if(f.remind)b.remind=b.prompt;
    if(f.type==='interval')b.interval_minutes=+f.mins||60;else if(f.type==='once'){b.day=f.on;b.at_time=f.at||'09:00'}else b.at_time=f.at||'09:00';
    if(f.type==='weekly')b.weekday=+f.day;
    try{await apiJSON('/api/tasks'+(t?'/'+encodeURIComponent(t.id):''),{method:t?'PUT':'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)});sh.close();refreshApp('jobs')}
    catch(e){toast(e.message,{kind:'err'})}},{kind:'primary'})]},
    t?null:kind,what,
    kField('How often',kSelect([{value:'daily',label:'Every day'},{value:'weekdays',label:'Every weekday'},{value:'weekly',label:'Every week'},{value:'interval',label:'Every so many minutes'},{value:'once',label:'Once'}],f.type,v=>{f.type=v;draw()})),when);
}

/* New mission: describe your own first (the brain drafts it, switched off, with what it may use),
   then the catalogue. */
function jobNewView(body){
  if(jobPicked()){const host=kEl('div','k-stack');jobCatalogue(host,jobMade);jobPaint(body,host);return}
  const box=kInput({rows:3,max:2000,value:JOBS.ask,label:'Describe your own',placeholder:'Watch my Downloads folder and tell me on Telegram what lands there',on:v=>{JOBS.ask=v}});
  box.onkeydown=e=>{if(e.key==='Enter'&&(e.metaKey||e.ctrlKey))jobDraftAI()};
  const host=kEl('div','k-stack');
  jobPaint(body,kHead({back:JOBS.installed.length?{label:'Your missions',on:()=>jobGo('list')}:null,title:'New mission',sub:'Say what should happen without you. You read what it may do before it can do anything.'}),
    JOBS.aiDraft?null:kAsk({title:'Is it something to reach, like \u201c40 students by March\u201d?',sub:'Then it\u2019s a goal. Bento thinks it through and sends out the missions for it.'},[kBtn('Start with a goal',()=>goalStartNew())]),
    kSec({title:'A job that runs the same way each time',sub:'On a schedule, or when something happens.'},JOBS.aiDraft?jobDraftCard(JOBS.aiDraft):kCard({},box,JOBS.draftErr?kNote(JOBS.draftErr,'err'):null,
      kBar({},kBtn(JOBS.drafting?'Drafting\u2026':'Draft it',jobDraftAI,{icon:'sparkles',disabled:JOBS.drafting}),
        kBtn('Build one by hand',()=>openFLW(),{kind:'quiet'}),JOBS.drafting?kText('This can take a minute.'):null))),
    host);
  jobCatalogue(host,jobMade);
}
function jobMade(res){
  JOBS.pick='';JOBS.want=null;
  toast('\u2713 '+res.flow.name+' runs '+(res.next||'when you say so'),{kind:'ok'});
  jobStudio(res.flow.name);
}
/* A mission from a sentence (POST /api/flows/draft, answered by this machine's brain), shown with
   what it would be allowed to do. It lands switched off: Turn it on is the grant, and it's the
   person's. The draft lives in JOBS: saving it broadcasts `fabric_defs`, which repaints this window
   while the request is in flight. */
async function jobDraftAI(){
  const req=(JOBS.ask||'').trim();if(!req)return toast('Say what it should do',{kind:'warn'});
  if(JOBS.drafting)return;
  JOBS.drafting=true;JOBS.draftErr='';refreshApp('jobs');
  try{const r=await apiJSON('/api/flows/draft',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({request:req})});JOBS.aiDraft=r;JOBS.ask=''}
  catch(e){JOBS.draftErr=e.message||String(e)}
  JOBS.drafting=false;refreshApp('jobs');
}
function jobDraftCard(r){
  const f=r.flow,grants=(r.would_grant||[]).filter(g=>g.effect!=='deny');
  const trig=(f.triggers||[]).map(t=>t.kind==='device'&&typeof devTrigWords==='function'?devTrigWords(t.config||{}):t.kind==='cron'?'on a schedule':t.kind==='os_event'?(t.config&&t.config.event==='file_change'?'when '+(t.config.path||'a folder')+' changes':'on '+(t.config&&t.config.event||'an event')):t.kind).join(', ');
  return kCard({mark:{icon:'sparkles',tint:JOB_TINT},title:f.name,sub:'Off until you turn it on',side:kBtn('Set aside',()=>{JOBS.aiDraft=null;refreshApp('jobs')},{size:'sm',kind:'quiet'})},
    kText(f.mission||f.description||''),
    kLines([trig?'Starts '+trig+'.':'Starts when you run it.','Team: '+((f.roster||[]).map(x=>x.subagent).join(', ')||'nobody yet')]),
    kSec({title:'It would be allowed to'},kLines(grants.map(jobGrantWords))),
    kBar({},kBtn('Turn it on',async()=>{JOBS.aiDraft=null;await enableFlow(f.name,true);jobStudio(f.name)},{kind:'primary',icon:'check'}),
      kBtn('Look at it first',()=>{JOBS.aiDraft=null;jobStudio(f.name)})));
}
/* A declared grant in words: "use read_file", "read ~/Downloads". The row's note is where the
   permission came from, which is the same on every line and tells the person nothing. */
function jobGrantWords(g){
  const r=String(g.resource||''),tail=r.replace(/^[a-z]+:(subagent\/)?/,'');
  const who=g.principal_kind==='subagent'?g.principal_id+' may ':'it may ';
  const verb={'tool.use':'use','fs.read':'read','fs.write':'write to','net.fetch':'fetch from',
    'agent.invoke':'hand work to','memory.read':'read memory','memory.write':'write memory',
    'mail.read':'read your mail','calendar.read':'read your calendar','skill.use':'use the skill',
    'agent.message':'ask','mcp.call':'call the MCP server','browser.read':'read pages, signed in as you, on',
    'browser.act':'click and type, as you, on','browser.commit':'post, send or submit on its own on'}[g.action];
  // a site's own warning rides on its read row (cdpbrowser.STRICT_SITES), said once
  if(g.action==='browser.read'&&/doesn't allow/.test(g.note||''))return who+verb+' '+tail+'. '+String(g.note).split('. ').slice(1).join('. ');
  if(!verb)return who+g.action+(tail?' '+tail:'');
  return who+verb+(tail&&!/memory|mail|calendar/.test(verb)?' '+tail:'');
}

/* Edit opens the editor for that mission. The editor reads the flows it knows, so they're loaded
   first, or Edit opened an empty new mission. */
async function jobEdit(name){
  if(typeof FLOWS_CACHE!=='undefined'&&!FLOWS_CACHE.some(f=>f.name===name)){
    try{const fl=await apiJSON('/api/flows');FLOWS_CACHE=fl.flows||[]}catch(e){return toast(String(e.message||e))}
  }
  if(!FLOWS_CACHE.some(f=>f.name===name))return toast('that mission no longer exists');
  openFLW(name);
}

async function jobRunNow(name){
  /* A mission that is switched off holds none of its permissions (enabling is what grants), so
     a run of it had every app call refused, with a refusal that said to add an app it already
     listed. Say so before it runs, and offer to turn it on. */
  const row=(JOBS.installed||[]).find(j=>j.name===name);
  const d=(typeof MSTUDIO==='object'&&MSTUDIO.d&&MSTUDIO.d.name===name)?MSTUDIO.d:null;
  const on=d?d.enabled:(row?row.enabled!==false:true);
  if(!on&&!(row&&row.kind==='desk')){
    const pick=await osDialog({title:'“'+name+'” is switched off',
      message:'A mission that is off holds none of its permissions, so the steps that need one will wait for you or be refused. Turn it on first?',
      confirmText:'Turn it on and run',altText:'Run it as it is'});
    if(!pick)return;
    if(pick===true&&typeof enableFlow==='function')await enableFlow(name,true);
  }
  try{
    const d=await (await fetch(`/api/jobs/${encodeURIComponent(name)}/run`,{method:'POST'})).json();
    if(d.error){toast(d.error);return}
    toast(`▶ ${name} started`);
    if(typeof fgWatch==='function')fgWatch(d.run_id);
  }catch(e){toast('could not start it')}
}
