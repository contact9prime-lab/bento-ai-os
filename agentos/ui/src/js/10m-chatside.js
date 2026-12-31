/* ---------------- the right side of a chat ----------------
   Asked for as "Chat can be more intuitive with Chat on the centre and actions on the right, this can be done for the goals,
   missions and everything else … everything I should be able to control through that and open their own panels too".

   Beside a chat stands what it is about: the goal, the project or the app it belongs to, what waits for you, what is being
   done this minute, what it made, and the services it used. Each has its controls here, and each opens its own window. With no
   chat open it shows what waits, what is being done, and your goals and projects, one press from the chat of each.

   It lists and decides nothing of its own. What the chat belongs to is /api/chat/side (chatside.py); a goal, a project and a
   mission are read from their own routes; and a control is the function its own page calls, always given the id of the thing
   it acts on, because another goal may be open in the Goals window at the same time.

   Faces: GUI and SUI. A phone opens it as a sheet over the chat (the same drawing). TUI: `bento home`, `bento goals`,
   `bento job` and `bento project` have the same controls. */
var CSIDE={cid:undefined,d:null,goal:null,proj:null,app:null,team:null,seq:0,t:0,el:null,more:{}};
function csdOpenIn(app,then){openApp(app);if(then)setTimeout(then,90)}
async function csdLoad(cid){
  const seq=++CSIDE.seq;if(CSIDE.cid!==cid)Object.assign(CSIDE,{cid,d:null,goal:null,proj:null,app:null,more:{}});
  let d=null,goal=null,proj=null,app=null,team=null;
  try{
    if(!cid){await Promise.all([homeLoad(true),typeof goalsList==='function'?goalsList(true):null]);proj=await apiJSON('/api/projects').catch(()=>null);team=await atsLoad()}
    else{
      d=await apiJSON('/api/chat/side/'+encodeURIComponent(cid));
      const a=d.about||{};
      if(a.kind==='goal')goal=await goalApi(goalUrl(a.id)).catch(()=>null);
      else if(a.kind==='project')proj=await projApi(projUrl(a.id)).catch(()=>null);
      else if(a.kind==='app')app=await apiJSON('/api/apps/'+encodeURIComponent(a.id)+'/versions').catch(()=>null);
    }
  }catch(e){d=CSIDE.d||{err:true}}
  if(seq!==CSIDE.seq)return;
  Object.assign(CSIDE,{d,goal,proj,app,team});csdPaint();
}
/* something changed: read it again in a moment, once however many said so, and only while somebody can see it */
function csdNews(ms){if(!CSIDE.el||!CSIDE.el.isConnected||CSIDE.t)return;CSIDE.t=setTimeout(()=>{CSIDE.t=0;if(chatRightShown()&&!document.hidden)csdLoad(currentConv||null)},ms||350)}
function csdPaint(){
  const el=CSIDE.el;if(!el||!el.isConnected||kHeld('chatside',csdPaint))return;
  const f=document.activeElement;if(f&&el.contains(f)&&/^(INPUT|TEXTAREA|SELECT)$/.test(f.tagName)&&f.value){f.addEventListener('focusout',()=>setTimeout(csdPaint,60),{once:true});return}   // not under somebody typing an answer
  const sc=el.scrollTop,keep=kKeep(el),d=CSIDE.d,kind=d&&d.about&&d.about.kind;
  const parts=CSIDE.cid===undefined?[]:!CSIDE.cid?csdDesk():!d?[kText('Reading\u2026')]:d.err?[kNote('Couldn\u2019t read what this chat is about.','warn'),kBar({},kBtn('Try again',()=>csdLoad(CSIDE.cid)))]:
    [kind==='goal'&&CSIDE.goal?csdGoal(CSIDE.goal):kind==='project'&&CSIDE.proj?csdProject(CSIDE.proj):kind==='app'?csdApp(d.about,CSIDE.app):null,csdYes(),csdWork(d,kind),csdMade(d.made),csdUsed(d.services),kind?null:csdFurther(d)];
  el.replaceChildren(kRoot(kPage({},kStack(...parts))));keep();el.scrollTop=sc;
}
function csdMore(id,rows,n){return rows.length<=n||CSIDE.more[id]?kList(rows):kStack(kList(rows.slice(0,n)),kBar({},kBtn('Show all '+rows.length,()=>{CSIDE.more[id]=1;csdPaint()},{size:'sm',kind:'quiet'})))}

/* ---- the goal ---- */
function csdGoal(g){
  const st=g.standing,m=g.mission,open=()=>goalOpen(g.id),s=m&&m.status,on=m&&m.state==='active',far=g.progress_words?g.progress_words.charAt(0).toUpperCase()+g.progress_words.slice(1):'';
  const top=kCard({pic:roomPic('goal',g.id,'goal:'+g.id),eyebrow:'Your goal',title:g.title,sub:far?'':g.target||''},st.progress!=null?kMeter(st.progress,far):null,
    kBar({},kChip(st.words,st.tone),g.left?kChip(g.left):null),
    kBar({},kBtn('Open the goal',open,{size:'sm',icon:'k_flag'}),kBtn('Show me',()=>lookOpen({kind:'goal',id:g.id}),{size:'sm',icon:'sparkles'}),(CSIDE.d||{}).about&&CSIDE.d.about.tied?csdOff():null));
  top.dataset.side='goal';
  // what it asks: a plain question or a yes is answered here; what needs its whole card (before it starts, a change of way) is one press away
  const asks=m?(m.waiting||[]):[],beside=new Set((m&&m.missions||[]).flatMap(x=>x.asks||[])),big=a=>a.first||a.kind==='brief'||a.kind==='turn';
  const said=document.querySelector('.chatwrap [data-chat-goal="'+CSS.escape(g.id)+'"][data-waits]');         // the chat itself asks it right now: once is enough
  const here=asks.filter(a=>!said&&!big(a)&&!(beside.has(a.id)&&a.kind!=='question')),far2=asks.some(big);
  const held=far2&&s&&s.ask&&asks.some(a=>big(a)&&a.id===s.ask);            // the card that says it waits has the button: never asked twice
  const ask=[far2&&!held?kAsk({title:'It needs your answer before it goes on'},[kBtn('Answer it',open,{kind:'primary',size:'sm'})]):null,...here.slice(0,1).map(pursuitWaiting),here.length>1?kBar({},kBtn('And '+(here.length-1)+' more',open,{size:'sm',kind:'quiet'})):null].filter(Boolean);
  if(!m&&g.next)ask.push(goalStepCard(g));
  if(!m)(g.questions||[]).slice(0,1).forEach(q=>ask.push(goalQuestionCard(g,q)));
  const say=m?kNow({small:true,tone:(PURSUIT_NOW[s.state]||PURSUIT_NOW.asleep)[0],icon:(PURSUIT_NOW[s.state]||PURSUIT_NOW.asleep)[1],eyebrow:'Right now',title:s.title,line:s.line||'',
    actions:[held?kBtn('Read it and answer',open,{size:'sm',kind:'primary'}):null,on?kBtn('Pause',()=>csdGo(pursuitDo('pause','','Paused. It does nothing until you say carry on.',{},m.id)),{size:'sm',icon:'k_pause'}):m.state==='paused'?kBtn('Carry on',()=>csdGo(pursuitDo('resume','','\u2713 Working again.',{},m.id)),{size:'sm',kind:'primary'}):null,
      on&&m.allin?goalAllInBtn(m):null,m.limits?kBtn('Limits',()=>goalLimits(m),{size:'sm',kind:'quiet'}):null].filter(Boolean)}):null;
  if(say)say.dataset.side='now';
  const sent=m?[...new Map([...(m.missions||[]),...(m.sent||[])].map(x=>[x.id,x])).values()]:[],aims=(g.aims||[]).filter(a=>a.state!=='done'),done=(g.aims||[]).length-aims.length,has=g.has&&g.has.counts;
  return kStack(top,ask.filter(Boolean).length?csdPart('asks','Needs you',...ask):null,say,
    sent.length?csdPart('missions','Missions',csdMore('missions',sent.map(x=>missionRow(x,m,true)),3)):null,
    aims.length?csdPart('way','The way there',kRoad(aims.slice(0,3).map(a=>({title:a.title,state:a.state==='todo'?'':a.state,sub:a.words||'',label:'Open '+a.title,on:()=>goalOpenAt(g.id,a.id)}))),aims.length>3||done?kText([done?done+' reached':'',aims.length>3?(aims.length-3)+' more after these':''].filter(Boolean).join(', ')):null):null,
    csdPart('controls','Change it',kList([
      kRow({lead:kMark('k_edit','','sm'),title:'The goal, its number or its day',on:()=>goalEditSheet(g)}),
      has?kRow({lead:kMark('folder','','sm'),title:'What it has so far',sub:[has.files?kCount(has.files,'file','files'):'',has.findings?kCount(has.findings,'finding','findings'):''].filter(Boolean).join(', ')||'Nothing yet',on:open}):null,
      g.tells?kRow({lead:kMark(g.tells.muted?'bell_off':'bell','','sm'),title:'News on your phone',sub:g.tells.muted?'Muted':'On',on:()=>phoneNewsSheet(g.tells,g.title,()=>csdNews(50))}):null].filter(Boolean))));
}
/* an ordinary chat that turned out to be about a goal: the person can say it isn't */
function csdOff(){const b=kBtn('Not this goal',()=>chatGoalUntie(CSIDE.cid),{size:'sm',kind:'quiet'});b.dataset.side='off';return b}
async function csdGo(p){await p;csdNews(30)}
function csdPart(id,title,...kids){const s=kSec({title},...kids);s.dataset.side=id;return s}

/* ---- the project ---- */
function csdProject(p){
  const top=kCard({mark:{icon:'k_layout',tint:p.tint},eyebrow:p.kind_label,title:p.title||p.name,sub:projStands(p)},
    kBar({},kBtn('Open the project',()=>csdOpenIn('projects',()=>projOpen(p.name)),{size:'sm',icon:'k_layout'}),p.site?kBtn('See its page',null,{href:p.site_url||projUrl(p.name,'/site/'),out:true,size:'sm'}):null));
  top.dataset.side='project';
  const miss=(p.missions||[]).map(m=>csdMissionRow({name:m.name,title:m.title,enabled:m.enabled},p.tint)),off=(p.extensions||[]).filter(x=>x.state!=='connected').length;
  const row=(icon,title,sub,tab)=>kRow({lead:kMark(icon,p.tint,'sm'),title,sub,on:()=>csdOpenIn('projects',()=>projOpen(p.name,tab))});
  return kStack(top,miss.length?csdPart('missions','Missions',csdMore('missions',miss,4)):null,
    csdPart('controls','Everything about it',kList([row('team','The team',kCount((p.team||[]).length,'person','people'),'team'),row('k_git','Versions',p.repo||'On this computer','code'),
      row('k_puzzle','Services it needs',off?kCount(off,'to set up','to set up'):'All set up','extensions'),row('k_book','What it knows',kCount((p.knowledge||{}).memories||0,'thing','things'),'knowledge')])));
}
/* a mission wherever it is listed here: on it runs, off it opens where what it may do is read before it's turned on */
function csdMissionRow(m,tint){
  const open=()=>csdOpenIn('jobs',()=>jobStudio(m.name));
  const r=kRow({lead:kMark('zap',tint||'','sm'),title:m.title,sub:m.enabled?'On':'Off. Open it to turn it on',on:open,acts:m.enabled?[kBtn('Run now',()=>jobRunNow(m.name),{size:'sm'})]:null});r.dataset.flow=m.name;return r;
}

/* ---- the app this chat is the panel of ---- */
function csdApp(a,v){
  const app={id:a.id,...(APPS['ua_'+a.id]||{}),name:(APPS['ua_'+a.id]||{}).title||a.title},n=((v||{}).versions||[]).length;
  const top=kCard({pic:kAppPic(app),eyebrow:'Your app',title:app.name||a.title},kBar({},kBtn('Open it',()=>openApp('ua_'+a.id),{size:'sm',kind:'primary'}),kBtn('In App Studio',()=>csdStudio(a.id),{size:'sm'})));
  top.dataset.side='app';
  return kStack(top,csdPart('controls','Change it',kList([kRow({lead:kMark('shield','','sm'),title:'What it may do',on:()=>csdStudio(a.id,'access')}),
    n?kRow({lead:kMark('k_git','','sm'),title:'Versions',sub:kCount(n,'saved','saved'),on:()=>csdStudio(a.id,'versions')}):null].filter(Boolean))));
}

function csdStudio(id,tab){csdOpenIn('studio',()=>{studioSelect(id);if(tab)setTimeout(()=>studioTab(tab),250)})}

/* ---- the same on every chat ---- */
function csdYes(){
  const mine=Object.entries(typeof APPROVALS!=='undefined'?APPROVALS:{}).filter(([,ev])=>ev&&ev.conversation_id&&ev.conversation_id===CSIDE.cid);
  return mine.length?csdPart('yes','Waiting for your yes',kList(mine.map(([id,ev])=>kRow({lead:kMark('shield','var(--warn)','sm'),title:(ev.card||{}).title||'A step',on:()=>approvalReveal(id),acts:[kBtn('Look',()=>approvalReveal(id),{size:'sm',kind:'primary'})]})))):null;
}
function csdWork(d,kind){
  const live=(d&&d.working)||[];if(!live.length)return null;
  return csdPart('work','Being done now',kStack(...live.slice(0,3).map(w=>{const c=homeWork(w);c.append(kBar({},kBtn('Stop',()=>{workStop(w);csdNews(800)},{size:'sm',kind:'quiet',icon:'stop'})));return c})));
}
function csdMade(items){
  const rows=(items||[]).map(it=>{
    if(it.kind==='app')return kRow({lead:kAppMark(it.icon,it.name,it.id,32),title:it.name,sub:it.waiting?'Needs your yes before it works':'App',on:()=>it.waiting?showConsent(it.id):openApp('ua_'+it.id),acts:[it.waiting?kBtn('Look',()=>showConsent(it.id),{size:'sm',kind:'primary'}):kBtn('Change it',()=>csdStudio(it.id),{size:'sm'})]});
    if(it.kind==='mission')return csdMissionRow(it);
    if(it.kind==='goal')return kRow({lead:kMark('k_flag','','sm'),title:it.name,sub:[it.state,it.left].filter(Boolean).join(' \u00b7 '),on:()=>goalOpen(it.id)});
    if(it.kind==='project')return kRow({lead:kMark('k_layout','','sm'),title:it.title,sub:it.sub,on:()=>csdOpenIn('projects',()=>projOpen(it.name))});
    return kRow({lead:kMark('folder','','sm'),title:it.name,sub:'File',on:()=>fileOpen(it.path,it.ext),acts:[kBtn('Download',()=>fileDownload(it.path),{size:'sm'})]});
  });
  return rows.length?csdPart('made','Made here',csdMore('made',rows,5)):null;
}
function csdUsed(list){
  return (list||[]).length?csdPart('used','Services it used',kList(list.map(s=>kRow({lead:kLogo(s.name,s.title,'sm'),title:s.title,sub:kCount(s.n,'time','times'),on:()=>csdConn(s.name)})))):null;
}
function csdConn(id){STORE_TAB='extensions';CONN.open=id;openApp('store');refreshApp('store')}
/* what an ordinary chat can become. Each starts where that thing is started, with this chat's words carried along */
function csdFurther(d){
  const said=(d.about||{}).title||'';
  return csdPart('further','Take it further',kList([
    kRow({lead:kMark('k_flag','','sm'),title:'Make it a goal',sub:'Bento works on it until it\u2019s reached',on:()=>goalStartNew(said)}),
    kRow({lead:kMark('clock','','sm'),title:'Do it regularly',sub:'A mission, on a day and time you pick',on:()=>{JOBS.want=null;csdOpenIn('jobs',()=>jobGo('new'))}}),
    kRow({lead:kMark('grid','','sm'),title:'Make an app of it',on:()=>csdSay('Make an app of this for me: ')}),
    kRow({lead:kMark('k_puzzle','','sm'),title:'Connect a service',on:()=>csdConn('')}),
    kRow({lead:kMark('k_phone','','sm'),title:'Carry on from your phone',on:()=>phoneSend()})]));
}
function csdSay(t){const i=$('#input');if(!i)return;i.value=t;i.dispatchEvent(new Event('input'));i.focus();i.setSelectionRange(t.length,t.length)}

/* who works in the open company: a department takes a task, a person answers. Pressing one writes its address, and you say the rest */
function csdTeam(d){
  const own=((d||{}).agents||[]).filter(a=>a.own),ds=(d||{}).departments||[];if(!ds.length)return null;
  const to=n=>()=>csdSay('@'+n+' ');
  const rows=[...ds.map(x=>{const r=kRow({lead:kMark('team',x.hex,'sm'),title:x.name,sub:'Department'+(x.head?', led by '+x.head:''),on:to(x.name)});r.dataset.to=x.name;return r}),
    ...own.map(a=>{const r=kRow({lead:kFace(avatarSrc(a.name)),title:a.name,sub:[a.title,a.dept].filter(Boolean).join(' \u00b7 '),on:to(a.name)});r.dataset.to=a.name;return r})];
  return csdPart('team',d.company||'Your team',csdMore('team',rows,5));
}

/* ---- no chat open: everything, one press from its chat ---- */
function csdDesk(){
  const h=(typeof HOME!=='undefined'&&HOME.d)||{},goals=(((typeof GOALS!=='undefined'&&GOALS&&GOALS.d)||{}).goals||[]).filter(g=>g.state==='active'&&coHere(g.company_name||'')),ps=((CSIDE.proj||{}).projects||[]).filter(p=>coHere((p.company||{}).name||'')).slice(0,4);
  const chat=cid=>()=>{if(typeof convTab==='function')convTab('goals');openConv(cid)};
  const wait=(h.waiting||[]).filter(w=>coHere(w.company_name)),away={};(h.waiting||[]).forEach(w=>{if(!coHere(w.company_name))away[w.company_name]=(away[w.company_name]||0)+1});
  const rest=Object.entries(away).map(([n,k])=>{const r=kRow({lead:kMark('bell','var(--warn)','sm'),title:n,sub:k===1?'One thing waits for you there':k+' things wait for you there',on:()=>coOpenNamed(n)});r.dataset.away=n;return r});
  return [wait.length||rest.length?csdPart('waiting','Waiting for you',wait.length?csdMore('waiting',wait.map(w=>kRow(homeWait(w))),4):null,rest.length?kList(rest):null):null,
    (h.working||[]).length?csdPart('work','Being done now',kStack(...h.working.slice(0,3).map(homeWork))):null,
    goals.length?csdPart('goals','Your goals',csdMore('goals',goals.map(g=>{const t=goalTint(g),r=kRow({lead:kMark('k_flag',t,'sm'),title:g.title,sub:[g.progress_words,g.standing.words].filter(Boolean).join(' \u00b7 '),on:g.conversation_id?chat(g.conversation_id):()=>goalOpen(g.id)});r.dataset.goal=g.id;return r}),5)):null,
    csdTeam(CSIDE.team),
    ps.length?csdPart('projects','Your projects',kList(ps.map(p=>kRow({lead:kMark('k_layout',p.tint,'sm'),title:p.title||p.name,sub:p.kind_label||'',on:()=>projChat(p.name,'')})))):null,
    csdPart('further','Start something',kBar({},kBtn('A goal',()=>goalStartNew(),{size:'sm',icon:'k_flag'}),kBtn('A mission',()=>csdOpenIn('jobs',()=>jobGo('new')),{size:'sm',icon:'zap'}),kBtn('A project',()=>csdOpenIn('projects',()=>projStartNew()),{size:'sm',icon:'k_layout'}),kBtn('An app',()=>openApp('studio'),{size:'sm',icon:'grid'}))),
  ];
}
