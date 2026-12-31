/* ================= Goals: what you want to reach, and the next thing to do about it =====================
   The page of agentos/goals.py, built from the kit (00l-kit.js, docs/design/guidelines.md) and
   nothing else. Three views over one answer (/api/goals):
   - the list: what today is about first, then every goal, then the paused and the reached;
   - a new goal: say it, see the plan (with who does Bento's parts), change it, keep it. The plan
     is the server's (/api/goals/draft), and nothing is kept until Keep;
   - one goal: with Bento working on it, what it is at, the smaller goals and the missions out for them (27i), and
     what it thinks; without, what starting would mean; the next step, what Bento needs to know, the road,
     and the goal's own chat beside it, which is the same thread as Chat's.

   goalToday() is the one drawing of "today's step": this app, the phone's Home, the desktop's Home
   and an empty chat all call it, so a step done in one place is done in every other.

   Nothing here decides anything: which company and which agents is worked out by the server, and a
   step's yes is a route. Text nodes only: a goal's words and a plan are words, never markup.
   Earlier files (01b, 06c, 10) call in before this one has run, so every entry point asks for
   GOALS first and the state is a var.

   GUI: this. TUI: `bento goals` (the same store, with the server down). SUI: this page; nothing here
   touches the compositor. */

var GOALS={view:'list',ask:null,ways:null,tab:'plan',d:null,one:null,id:'',busy:'',err:'',form:null,draft:null,seq:0,at:0,where:'',chatEl:null,chatCid:'',more:false,offer:'',part:'',mind:null,mid:'',md:null,stop:''};
var GOAL_TINTS=['#0f766e','#6d5bd0','#c2570c','#0369a1','#a21caf','#4d7c0f'];
var GOAL_IDEAS=['Run a half marathon in March','Get ten paying customers by the end of March','Pass my driving test','Finish a first draft of my book by summer'];

function goalWin(){return (winsOf('goals')||[])[0]}
function goalRoot(){const w=goalWin(),b=w&&w.el.querySelector('.wbody');return b&&b.querySelector(':scope > .k')}
function goalUrl(id,rest){return '/api/goals/'+encodeURIComponent(id)+(rest||'')}
async function goalApi(path,method,body){
  const o={method:method||'GET'};
  if(body!==undefined){o.headers={'Content-Type':'application/json'};o.body=JSON.stringify(body)}
  return apiJSON(path,o);
}
function goalTint(g){let h=0;for(const c of String(g.id||g.title||''))h=(h*31+c.charCodeAt(0))>>>0;return GOAL_TINTS[h%GOAL_TINTS.length]}
function goalNumber(n,unit){return (Math.round(n*100)/100).toLocaleString()+(unit?' '+unit:'')}

async function renderGoals(body,w){
  stopWinTicks(w);
  body.style.cssText='padding:0;height:100%';
  if(!body.querySelector(':scope > .k'))body.replaceChildren(kRoot());
  await goalLoad();
  let n=0;                                               // a mission at work on it says more every few seconds, and what its chat is doing changes by itself
  winTick(w,()=>{const g=GOALS.one,c=GOALS.view==='one'&&goalTalking(g)&&w.el.querySelector('[data-asked=chat] .k-now-l'),t=c&&actText(g.conversation_id);if(t){const s=t.charAt(0).toUpperCase()+t.slice(1)+'.';if(c.textContent!==s)c.textContent=s}},1000,{key:'goaltalk',now:false});
  winTick(w,()=>{if(['one','mind','mission'].includes(GOALS.view))kTick(body)},1000,{key:'goalclock',now:false});
  // one of its missions, open in this window: what it does shows as it happens, like the same page in Missions
  winTick(w,async()=>{const o=GOALS.md,id=GOALS.mid;if(GOALS.view!=='mission'||!o||!o.open||!id)return;
    const d=await goalApi('/api/goals/missions/'+encodeURIComponent(id)).catch(()=>null),same=x=>JSON.stringify(x,(k,v)=>k==='at_now'?undefined:v);
    if(d&&GOALS.view==='mission'&&GOALS.mid===id&&same(d)!==same(GOALS.md)){GOALS.md=d;goalPaint()}},3000,{key:'goalmission',now:false});
  winTick(w,async()=>{const g=GOALS.one,m=g&&g.mission,h=g&&g.now&&g.now.help;if(!['one','mind'].includes(GOALS.view)||!m&&!(h&&h.state==='making'))return;
    const on=m&&(['reading','working','thinking','studying','yes'].includes(m.status.state)||m.asked&&m.asked.state!=='done'||(m.missions||[]).some(x=>x.standing.state==='working')||m.state==='active'&&!(m.approaches||[]).length);
    if(m&&!(h&&h.state==='making')&&!on&&++n%10)return;
    if(GOALS.view==='mind')return goalLoad();
    const d=await goalApi(goalUrl(GOALS.id)).catch(()=>null),same=x=>JSON.stringify(x,(k,v)=>k==='at'?undefined:v);
    if(d&&GOALS.one&&d.id===GOALS.one.id&&same(d)!==same(GOALS.one)){GOALS.one=d;goalPaint()}},3000,{key:'goal',now:false});
}
/* The list, kept for a moment: Home, the phone and an empty chat all ask for it. */
async function goalsList(fresh){
  if(typeof GOALS==='undefined'||!GOALS)return null;
  if(!fresh&&GOALS.d&&Date.now()-GOALS.at<15000)return GOALS.d;
  if(!GOALS.wait)GOALS.wait=goalApi('/api/goals').then(d=>{GOALS.d=d;GOALS.at=Date.now();if(typeof goalDeskSet==='function')goalDeskSet((d.goals||[]).some(g=>g.state==='active'));return d}).catch(()=>GOALS.d).finally(()=>{GOALS.wait=null});
  return GOALS.wait;
}
async function goalLoad(){
  const seq=++GOALS.seq;GOALS.err='';
  try{
    const d=await goalApi('/api/goals');if(seq!==GOALS.seq)return;
    GOALS.d=d;GOALS.at=Date.now();
    if(['one','mind','mission'].includes(GOALS.view)&&GOALS.id){
      const one=await goalApi(goalUrl(GOALS.id)).catch(e=>({error:e.message}));
      if(seq!==GOALS.seq)return;GOALS.one=one;
      if(GOALS.view==='mission'){const d=await goalApi('/api/goals/missions/'+encodeURIComponent(GOALS.mid)).catch(()=>null);if(seq!==GOALS.seq)return;
        if(d)GOALS.md=d;else GOALS.view='one'}                       // one that is gone: back on its goal, never an empty page
      const m=goalThinkOpen(one);if(GOALS.view==='mind'&&!m)GOALS.view='one';
      if(GOALS.view==='mind'){const d=await pursuitApi('/'+encodeURIComponent(m.id)).catch(()=>null);if(seq!==GOALS.seq)return;
        if(d){pursuitTake(d);const same=x=>JSON.stringify(x,(k,v)=>k==='at'?undefined:v),old=GOALS.mind;GOALS.mind=d;if(old&&same(old)===same(d)&&goalRoot()&&goalRoot().querySelector('.k-tabs')&&!GOALS.err)return}}
    }
  }catch(e){GOALS.err=e.message}
  goalPaint();
}
/* The places outside the app that show today's step, after something changed it. */
function goalsElsewhere(){
  if(typeof homeRender==='function')homeRender();
  if(typeof goalWelcome==='function')goalWelcome();
}
async function goalsChanged(){
  await goalsList(true);
  if(typeof briefLoad==='function')await briefLoad();     // a due step is a Brief item too
  if(goalRoot())await goalLoad();
  goalsElsewhere();
}
function goalOpen(id){openApp('goals');GOALS.view='one';GOALS.id=id;GOALS.one=GOALS.mind=GOALS.md=null;GOALS.mid=GOALS.stop='';GOALS.more=false;GOALS.tab='';goalLoad()}
/* the goal, on the way there, at one smaller goal: where a mission's page sends you back to */
function goalOpenAt(id,aim){goalOpen(id);GOALS.tab='way';GOALS.stop=aim||''}
function goalMissionBack(aim){GOALS.view='one';GOALS.mid='';GOALS.md=null;if(aim!==undefined){GOALS.tab='way';GOALS.stop=aim||''}goalPaint();goalLoad()}
function goalStartNew(said){openApp('goals');GOALS.view='new';GOALS.form={text:said||'',start:'',due:''};GOALS.draft=GOALS.ask=GOALS.ways=null;return goalLoad()}
/* The same, planned at once: what setup hands over (14b), so a goal is planned in one place. */
function goalPlanNow(said){return goalStartNew(said).then(()=>goalMakeDraft())}
/* a turn in the open goal's own chat began or ended (09-websocket.js): the page says so in the same moment */
function goalHear(cid,on){
  if(typeof GOALS==='undefined'||!GOALS||!['one','mission'].includes(GOALS.view)||!GOALS.one||GOALS.one.conversation_id!==cid||!goalRoot())return;
  if(on)goalPaint();else goalLoad();
}
function goalBack(){GOALS.view='list';GOALS.id='';GOALS.one=null;goalPaint()}

function goalPaint(){
  const root=goalRoot();if(!root||kHeld('goals',goalPaint))return;
  if(GOALS.view==='mind'&&!GOALS.mind&&GOALS.one&&!GOALS.err)goalLoad();
  if(['one','mission'].includes(GOALS.view)&&kChatBusy(GOALS.chatEl,goalPaint))return;   // not under somebody typing in its chat
  const cursor=kChatCursor(GOALS.chatEl);
  // where the page is scrolled belongs to the page (`where`), never to when the list was read (`at`): sharing one name
  // sent the page back to its top after every reload, which is after every answer and every mission's news
  const at=GOALS.view+GOALS.id+(GOALS.view==='mission'?GOALS.mid:''),sc=GOALS.where===at?root.scrollTop:0,back=kKeep(root),page=kPage(['one','mind','mission'].includes(GOALS.view)?{wide:true}:{});
  if(GOALS.err)page.append(kNote(GOALS.err,'err'));
  else if(!GOALS.d)page.append(kText('loading…'));
  else if(GOALS.view==='new')goalNew(page);
  else if(GOALS.view==='one')goalOne(page);
  else if(GOALS.view==='mind')goalMindPage(page,GOALS.one);
  else if(GOALS.view==='mission')goalMissionPage(page,GOALS.one);
  else if(GOALS.view==='set')goalSet(page);
  else goalList(page);
  kShow(root,page,at);back();cursor();root.scrollTop=sc;if(GOALS.view!=='one'||GOALS.one)GOALS.where=at;   // another goal opens at its top
}
async function goalDo(key,fn){
  if(GOALS.busy)return null;
  GOALS.busy=key;let r=null;
  try{r=await fn()}catch(e){toast(String(e.message||e),{kind:'err'})}
  GOALS.busy='';
  return r;
}

/* ---- today's step: one drawing, everywhere ------------------------------------------------- */
async function goalStep(gid,sid,body,said){
  const r=await goalDo('step',()=>goalApi(goalUrl(gid,'/steps/'+encodeURIComponent(sid)),'POST',body));
  if(!r)return;
  const n=r.next;
  if(body.action==='done')toast('✓ Done. '+(n?'Next: '+n.title+(n.when?', '+n.when:''):'That was the last step in the plan.'));
  else if(body.action==='move')toast('Moved to '+(said||'tomorrow')+'.',said?{}:{label:'Another day',go:()=>goalDaySheet(gid,sid),ms:7000});
  else if(body.action==='now')toast(said);
  else if(body.action==='answer')toast('✓ Thanks. '+((r.standing||{}).state==='reached'?'':'Bento plans around it.'));
  await goalsChanged();
}
function goalDaySheet(gid,sid){
  let day='';
  const i=kInput({type:'date',label:'Day',on:v=>{day=v}});
  const go=kBtn('Move it',()=>{if(!day)return i.focus();sh.close();goalStep(gid,sid,{action:'move',due:day},new Date(day+'T12:00').toLocaleDateString(undefined,{weekday:'long',day:'numeric',month:'long'}))},{kind:'primary'});
  const sh=kSheet({title:'Which day?',sub:'The step moves. Nothing else in the plan does.',actions:[kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),go]},kField('Day',i));
}
/* One goal's next step, with the taps that answer it. `named` says whose step it is. */
function goalStepCard(g,named){
  const s=g.next,t=goalTint(g);if(!s)return null;
  const h=g.now&&g.now.step&&g.now.step.id===s.id&&g.now.help,has=h&&h.choose?'Bento has '+kCount(h.choose.options.length,'idea','ideas')+' for you':h&&(h.ready||[]).length?'Bento has it ready for you':h&&h.state==='making'?'Bento is doing its part first':'';
  const about=named?[g.title+(g.left?', '+g.left:''),has].filter(Boolean).join('. ')+(has?'.':''):(s.detail||'');
  const day=s.due_now?(s.when&&s.when!=='today'?s.when:'Today'):(s.when||'Next');
  const c=kCard({tint:t,mark:{icon:s.kind==='checkpoint'?'k_flag':s.kind==='work'?'sparkles':'zap',tint:t},
    title:day.charAt(0).toUpperCase()+day.slice(1)+': '+s.title,sub:about});
  if(s.kind==='work')return kKids(c,[kText('Bento is doing this one.')]);
  if(s.kind==='checkpoint')c.append(kBar({},kBtn('Yes',()=>goalStep(g.id,s.id,{action:'answer',note:'Yes'}),{kind:'primary',icon:'check'}),
    kBtn('Not yet',()=>goalStep(g.id,s.id,{action:'answer',note:'Not yet'}))));
  else c.append(kBar({},h&&(h.choose||(h.ready||[]).length)?kBtn(h.choose?'See the ideas':'See it',()=>goalOpen(g.id),{kind:'primary',icon:'sparkles'}):null,
    kBtn('I did it',()=>goalStep(g.id,s.id,{action:'done'}),{kind:h&&(h.choose||(h.ready||[]).length)?'':'primary',icon:'check'}),
    s.due_now?kBtn('Not today',()=>goalStep(g.id,s.id,{action:'move'})):null));
  return c;
}
function goalQuestionCard(g,q,named){
  const send=v=>{v=String(v||'').trim();if(!v)return i&&i.focus();if(i)kUsed(i);goalStep(g.id,q.id,{action:'answer',note:v})};
  const c=kCard({title:q.title,sub:named?g.title:(q.detail||'')});
  let i=null;
  if((q.options||[]).length)c.append(kBar({},...q.options.map(o=>kBtn(o,()=>send(o),{size:'sm'}))));
  i=kInput({placeholder:(q.options||[]).length?'Or say it your way':'Your answer',label:q.title,enter:send});
  c.append(i,kBar({},kBtn('Answer',()=>send(i.value),(q.options||[]).length?{size:'sm'}:{})));
  return c;
}
/* What today is about: at most `max` cards. Null with nothing due. */
function goalToday(max,o){
  if(typeof GOALS==='undefined'||!GOALS||!GOALS.d)return null;
  const out=[];
  (GOALS.d.due||[]).filter(g=>!(o&&o.of)||o.of.some(x=>x.id===g.id)).forEach(g=>{
    if(g.next&&g.next.due_now&&g.next.kind!=='work')out.push(goalStepCard(g,true));
    if(!(o&&o.stepsOnly))(g.questions||[]).slice(0,1).forEach(q=>out.push(goalQuestionCard(g,q,true)))});
  return out.length?out.slice(0,max||3):null;
}

/* ---- the list ---------------------------------------------------------------------------- */
function goalList(page){
  if(!(GOALS.d.goals||[]).length)return goalFirst(page);
  const see=coScope('goals',GOALS.d.goals,g=>g.company_name||'',g=>g.questions.length||(g.next&&g.next.due_now&&g.next.kind!=='work'),goalPaint);
  const rows=see.rows,on=rows.filter(g=>g.state==='active'),off=rows.filter(g=>g.state!=='active');
  const today=goalToday(4,{of:rows});
  page.append(kHead({title:'Goals',sub:'What you want to reach, and the next thing to do about it.',
    actions:[kBtn('New goal',()=>goalStartNew(),{kind:today?'':'primary',icon:'plus'})]}));
  if(see.bar)page.append(see.bar);
  if(!rows.length)page.append(kEmpty({icon:'k_flag',title:COLOOK.name+' has no goal yet',body:'Say what it should reach, and Bento plans it.',action:kBtn('New goal',()=>goalStartNew(),{kind:'primary'})}));
  if(today)page.append(kSec({title:'Today'},kGrid(380,...today)));
  const of=GOALS.d.offer;                                  // a company with something it is for, and nothing working on that yet
  if(of){const c=kAsk({title:'Let '+of.name+' work on what it\u2019s for',sub:of.objective},[kBtn('Set it up',()=>pursuitNew(of.objective,{company:of.name}))]);c.dataset.pursuit='offer';page.append(c)}
  if(on.length)page.append(kSec({title:'Your goals'},kGrid(380,...on.map(goalCard))));
  if(off.length)page.append(kSec({title:'Paused and finished'},kList(off.map(g=>({lead:kMark(g.state==='reached'?'check':'k_flag',goalTint(g),'sm'),
    title:g.title,sub:[g.target,g.progress_words].filter(Boolean).join(' · '),meta:[kChip(g.standing.words,g.standing.tone)],on:()=>goalOpen(g.id)})))));
}
function goalCard(g){
  const st=g.standing,n=g.next;
  const c=kCard({on:()=>goalOpen(g.id),pic:gbPic('goal:'+g.id),title:g.title,sub:g.target||'',label:'Open '+g.title,
    side:kChip(st.words,st.tone)});
  if(st.progress!=null)c.append(kMeter(st.progress,g.progress_words));
  const m=g.working,at=(g.aims||[]).find(a=>a.state==='now');
  if(at)c.append(kText('Now: '+at.title));
  if(n&&(!m||n.kind!=='work'))c.append(kText((m?'Yours: ':'Next: ')+n.title+(n.when?', '+n.when:'')));
  if(m&&!at)c.append(kText(m.say));
  const foot=[g.left,g.company_name,m?kChip(m.waiting?'Waiting for you':m.state==='paused'?'Bento is paused':m.status.title,m.waiting?'warn':m.state==='paused'?'':'ok'):'',g.questions.length?kChip(kCount(g.questions.length,'question for you','questions for you'),'warn'):''].filter(Boolean);
  if(foot.length)c.append(kBar({},...foot.map(f=>f instanceof Node?f:kChip(f))));
  return c;
}
function goalFirst(page){
  page.append(kHead({title:'What do you want to reach?',sub:'Say it in your own words. Bento works out a plan, does its own part, and brings you the next step on the day.'}));
  GOALS.form=GOALS.form||{text:'',start:'',due:''};
  goalSay(page);
}

/* ---- a new goal -------------------------------------------------------------------------- */
function goalNew(page){
  const a=GOALS.ask,mid=!GOALS.draft&&!GOALS.drafting;
  page.append(kHead({back:{label:'Goals',on:goalBack},eyebrow:GOALS.draft||!GOALS.form||!GOALS.form.text||!(a||GOALS.ways)?'':GOALS.form.text.slice(0,90),
    title:GOALS.draft?'Your plan':mid&&GOALS.ways?'Ways to get there':mid&&a?'First, a little more':'New goal',
    sub:mid&&GOALS.ways?'Each one is real, and none of them is certain. Choose one, and Bento plans it.':mid&&a?'What you say here changes the plan. Leave any of it to Bento.':GOALS.draft?'Change anything. Nothing is kept until you keep it, and the plan can change later too.':'Say it in your own words. You see the plan before anything is kept.'}));
  if(GOALS.draft)goalDraft(page);else if(GOALS.drafting||!goalNewStage(page))goalSay(page);
}
function goalSay(page){
  const f=GOALS.form||(GOALS.form={text:'',start:'',due:''});
  if(GOALS.drafting){
    const at=GOALS.drafting;
    page.append(kCard({tint:GOAL_TINTS[0],mark:{icon:'sparkles',tint:GOAL_TINTS[0]},title:{clear:'Reading what you want',ways:'Looking for ways that suit you',plan:'Working out a plan'}[at]||'Working out a plan',sub:f.text},
      kSteps([{label:'What only you can say',state:at==='clear'?'now':'done'},...(at==='ways'||GOALS.ways?[{label:'Ways to get there',state:at==='ways'?'now':'done'}]:[]),{label:'The steps, the dates and who does what',state:at==='plan'?'now':''},{label:'You check it'}]),
      kBar({},kClock(GOALS.draftAt||Date.now()/1000,'At it for '))));
    return;
  }
  const t=kInput({rows:3,placeholder:'I want to…',label:'What you want to reach',value:f.text,max:1200,on:v=>{f.text=v}});
  page.append(kCard({},kField('What do you want to reach?',t,'A finish line helps: a number, a date, a thing that exists.'),
    kGrid(240,kField('Where are you now?',kInput({placeholder:'I run 5 km twice a week',value:f.start,max:200,on:v=>{f.start=v}})),
      kField('By when?',kInput({type:'date',value:f.due,on:v=>{f.due=v}}),'Leave it empty if there is no date.')),
    kBar({},kBtn('Make a plan',()=>{if(f.text.trim().length<4)return t.focus();goalMakeDraft()},{kind:'primary',icon:'sparkles'}))));
  page.append(kSec({title:'Or start from one of these'},kBar({},...GOAL_IDEAS.map(x=>kBtn(x,()=>{f.text=x;goalPaint();},{size:'sm'})))));
}
async function goalMakeDraft(){
  const f=GOALS.form,a=GOALS.ask,w=GOALS.ways,said=goalSaid();
  GOALS.draftAt=Date.now()/1000;GOALS.drafting=w||a&&(a.straight||!a.open)?'plan':a?'ways':'clear';goalPaint();
  try{
    const r=await goalApi('/api/goals/draft','POST',{text:f.text,start:f.start,due:f.due,answers:said,open:!!(a&&a.open),way:w?w.took:'',straight:!!(a&&a.straight)});
    if(r.stage==='ask')GOALS.ask={...r,at:0,got:[]};
    else if(r.stage==='ways')GOALS.ways=r;
    else GOALS.draft=r;
  }catch(e){toast(String(e.message||e),{kind:'err'});if(w)w.took='';else if(a)a.at=Math.max(0,a.ask.length-1)}
  GOALS.drafting=false;GOALS.view='new';goalPaint();
}
function goalDraft(page){
  const d=GOALS.draft,cos=GOALS.d.companies||[];
  if(d.no_plan)page.append(kNote('No plan yet: '+d.no_plan+'. Keep the goal and add steps yourself, or talk about it with Bento.','warn'));
  goalPlanShort(page,d);
  page.append(kFold('Change the goal, the date or who works on it',{},
    kField('Goal',kInput({value:d.title,max:100,on:v=>{d.title=v}})),
    kGrid(240,kField('How you\'ll know',kInput({value:d.target,max:200,placeholder:'What is true when it\'s reached',on:v=>{d.target=v}})),
      kField('By when',kInput({type:'date',value:d.due,on:v=>{d.due=v}}))),
    cos.length?kField('Who works on it',kSelect([{value:'none',label:'Bento and your own agents'},...cos.map(c=>({value:c.name,label:c.name}))],
      d.company_name||'none',v=>{d.company=v;d.company_name=v==='none'?'':v;d.offer=null;goalPaint()}),'Bento picked this from what the goal needs. A step can still go to somebody else.'):null));
  const steps=d.plan||[];
  if(steps.length)page.append(kFold('The whole plan, '+kCount(steps.filter(s=>s.kind!=='question').length,'step','steps'),{},
    kFlow(steps.filter(s=>s.kind!=='question').map(s=>goalPart(s,()=>{d.plan=steps.filter(x=>x!==s);goalPaint()})))));
  const qs=steps.filter(s=>s.kind==='question');
  if(qs.length)page.append(kSec({title:'What Bento will ask you',sub:'They wait on the goal until you answer.'},
    kList(qs.map(q=>({lead:kMark('k_info',GOAL_TINTS[1],'sm'),title:q.title,sub:q.detail||'',meta:[goalDrop(()=>{d.plan=steps.filter(x=>x!==q);goalPaint()},q.title)]})))));
  if((d.dropped||[]).length)page.append(kNote('Left out: '+d.dropped.join('; '),''));
  const o=d.offer&&d.offer.worth?d.offer:null;
  if(o)page.append(kCard({selected:true,mark:{icon:'sparkles',tint:GOAL_TINTS[1]},title:'Bento can start on its part now',sub:goalShare(o)},...goalAgree(o)));
  page.append(kBar({end:true,stay:true},kBtn('Say it differently',()=>{GOALS.draft=GOALS.ask=GOALS.ways=null;goalPaint()},{kind:'quiet'}),
    kBtn('Keep this goal',()=>goalKeep(false),o?{}:{kind:'primary',icon:'check'}),o?kBtn('Keep it and let Bento start',()=>goalKeep(true),{kind:'primary',icon:'sparkles'}):null));
}
function goalDrop(on,what){const b=kBtn('',on,{kind:'quiet',size:'sm',icon:'x',title:'Leave this out'});b.setAttribute('aria-label','Leave out '+what);return b}
function goalPart(s,drop,on){
  const mine=s.kind==='work';
  return {title:s.title,sub:[s.state==='done'?'✓ Done':mine&&s.state==='doing'?'Being done now':mine&&s.wait?s.wait+(s.when&&!/^Starts (on |tomorrow)/.test(s.wait)?' · by '+s.when:''):s.when,s.kind==='checkpoint'?'checkpoint':'',s.late>=2&&['todo','doing'].includes(s.state)?s.late+' days late':''].filter(Boolean).join(' · '),
    lines:[s.mission?'Mission: \u201c'+s.mission.title+'\u201d · '+s.mission.words:'',s.detail].filter(Boolean),tint:mine?GOAL_TINTS[1]:s.kind==='checkpoint'?GOAL_TINTS[2]:GOAL_TINTS[0],on,label:on?'Change '+s.title:undefined,
    state:s.state==='done'?'done':s.state==='doing'?'now':'',
    side:drop?kBar({},mine?kChip(goalWho(s),'acc'):null,goalDrop(drop,s.title)):mine?kChip(goalWho(s),'acc'):s.state==='missed'?kChip('Not reached','warn'):null};
}
function goalWho(s){return s.owner_words&&s.owner_words!=='Bento'?s.owner_words.charAt(0).toUpperCase()+s.owner_words.slice(1):'Bento'}
async function goalKeep(work){
  const d=GOALS.draft;
  const r=await goalDo('keep',()=>goalApi('/api/goals','POST',{title:d.title,target:d.target,due:d.due,start:d.start,why:d.why,plan:d.plan,company:d.company,unit:d.unit,from_n:d.from_n,to_n:d.to_n,work:!!work,offered:!!(d.offer&&d.offer.worth),fit:d.fit||undefined,fit_do:d.fit_do||undefined}));
  if(!r)return;
  GOALS.draft=GOALS.ask=GOALS.ways=GOALS.form=null;
  const no=(r.dropped||[]).find(x=>x.startsWith('Bento couldn'));
  toast(no||(work?'✓ Kept, and Bento is on it. It studies first.':'✓ Kept. The next step comes to you on the day.'),no?{kind:'warn'}:{});
  goalOpen(r.goal.id);goalsList(true).then(goalsElsewhere);
}

/* saying what it may do before Bento starts, for a company's own aim or a goal somebody wants to change first */
function goalSet(page){
  if(PURSUIT.draft)return page.append(pursuitForm(PURSUIT.draft));
  page.append(kHead({back:{label:'Goals',on:goalBack},title:PURSUIT.drafting?'Working it out':'A goal for Bento to work on',sub:PURSUIT.said}));
  if(PURSUIT.drafting)page.append(kSteps([{label:'How to count it, and what it may need',state:'now'},{label:'You check it'}]));
  else page.append(PURSUIT.err?kNote(PURSUIT.err,'err'):null,kBar({},kBtn('Try again',pursuitDraft,{kind:'primary'})));
}

/* ---- one goal ---------------------------------------------------------------------------- */
function goalOne(page){
  const g=GOALS.one;
  if(!g)return page.append(kText('loading…'));
  if(g.error)return page.append(kHead({back:{label:'Goals',on:goalBack},title:'Not here'}),kNote(g.error,'warn'));
  const t=goalTint(g),st=g.standing,acts=g.steps.filter(s=>s.kind!=='question');
  const main=kStack();
  const how=g.to_n!=null&&g.progress_words||'';        // what somebody wants to know first is how far they are
  main.append(kHead({strip:true,back:{label:'Goals',on:goalBack},eyebrow:how?g.title:'',title:how?how.charAt(0).toUpperCase()+how.slice(1)+(/[.!?]$/.test(how)?'':'.'):g.title,sub:how?'':g.target,tint:t,pic:roomPic('goal',g.id,'goal:'+g.id),
    facts:[g.mission&&st.words==='Just started'&&(g.mission.missions||[]).length>1?null:kChip(st.words,st.tone),g.left,g.due_words,g.company_name].filter(Boolean),
    actions:[kBtn('Show me',()=>lookOpen({kind:'goal',id:g.id}),{icon:'sparkles',size:'sm'}),kBtn('Change the goal',()=>goalEditSheet(g),{icon:'k_edit',size:'sm'}),g.mission&&g.mission.allin&&g.mission.state==='active'?goalAllInBtn(g.mission):null,phoneNewsBtn(g.tells,g.title,goalPaint),coSwitch(g.company_name||'')].filter(Boolean)}));
  // what it has so far: under the title, or on a goal Bento works on the tab Files, always the same one
  const shelf=g.mission?null:goalShelf(g);if(shelf)main.append(shelf);
  if(g.busy&&!g.mission&&(g.now||{}).kind!=='bento')main.append(kNote('Bento is working on this now: '+g.busy,'ok'));
  if(g.state==='paused'&&!g.mission)main.append(kNote('Paused. Nothing comes to you until it is active again.',''),kBar({},kBtn('Carry on',()=>goalPut(g,{state:'active'}),{kind:'primary'})));
  if(st.state==='date')main.append(kCard({title:'Did you get there?',sub:'The finish date has passed.'},kBar({},kBtn('Yes, reached',()=>goalPut(g,{state:'reached'}),{kind:'primary',icon:'check'}),
    kBtn('Not yet, move the date',()=>goalEditSheet(g)))));
  if(g.mission)pursuitTake(g.mission);
  else if(g.state==='active'){
    // with no step left and somebody to do the work, letting Bento work out the way is the next thing, so it takes that card's place
    const bare=(g.now||{}).kind==='empty'&&(g.offer||g.untied),now=bare?(goalTalking(g)||goalUses(g)?kStack(goalTalking(g)?goalTalkCard(g):null,goalUses(g)):null):goalNow(g);
    // what Bento asks stands above what it is doing; something due today from the person stays first
    const first=g.ask&&!((g.now||{}).step||{}).due_now;
    if(first)goalStart(main,g,bare);
    if(now)main.append(now);
    if(!first)goalStart(main,g,bare);
  }
  if(!g.mission&&g.past){pursuitTake(g.past);const on=pursuitOnward(g.past);if(on)main.append(on)}
  if(!g.mission&&(g.aims||[]).length)main.append(goalWay(g));
  main.append(goalParts(g,acts));
  page.append(kBeside(main,goalChatBox(g),goalPaint));
}
/* ---- letting Bento work on it by itself ------------------------------------------------------ */
function goalShare(o){
  const all=o.bento+o.yours;
  return (o.bento?(o.bento===all?(all===1?'The step left is':'All '+all+' steps left are'):o.bento+' of the '+all+' steps left '+(o.bento===1?'is':'are'))+' Bento\u2019s. ':'')
    +'It studies first, sets smaller goals on the way, sends out missions, and learns from what each one brings back.'+(o.yours?' Yours still come to you on their day.':'');
}
/* what saying Start means, the same words as on the set-up page */
function goalAgree(o){
  const l=o.limit_words||{};
  return [kGrid(240,kStack(kText('It asks you every time before it would:',true),kLines((o.risk_words||[]).length?o.risk_words.map(r=>PURSUIT_ASKS[r.id]||r.words):['Send, post, buy or change anything outside this computer'])),
    kStack(kText('Without asking it may:',true),kLines(o.may||[]))),
    kText('Limits: '+[l.looks_day,l.sends_day,l.tokens_day].filter(Boolean).join(', ')+'. Change them any time, and Pause stops it at once.')];
}
/* on the page itself, never behind a tab: one line, and what it means once they ask or when there is nothing else to do */
function goalStart(main,g,bare){
  const o=g.offer;if(g.mission||g.state!=='active')return;
  const same=g.untied&&!goalApart(g.untied.id,g.id);
  if(same)main.append(kAsk({title:'“'+g.untied.title+'” is already being worked on',sub:'If it\u2019s the same thing, make them one: it works from this plan and ticks its steps here.'},
    [kBtn('They\u2019re different',()=>{goalApart(g.untied.id,g.id,true);goalPaint()}),kBtn('Make them one',()=>goalTie(g.id,g.untied.id),{kind:'primary'})]));
  if(!o||same)return;
  const see=()=>{GOALS.offer=g.id;goalPaint()},startIt=async()=>{const r=await goalDo('start',()=>goalApi(goalUrl(g.id,'/mission'),'POST',{}));if(r){toast('✓ Bento is on it. It studies first.');GOALS.one=r;pursuitLoad();goalsChanged()}};
  if(!bare&&g.ask&&GOALS.offer!==g.id){                         // asked, on top, once: the same question as in the Brief and on a phone
    const yes=kBtn('Yes, start it',startIt,{kind:'primary',icon:'sparkles'});yes.dataset.goal='start';
    const c=kCard({selected:true,big:true,eyebrow:'Bento asks',title:'Shall I run a mission on this goal?',sub:g.ask},
      kBar({},yes,kBtn('What it may do',see),kBtn('Not now',async()=>{const r=await goalDo('nomission',()=>goalApi(goalUrl(g.id,'/mission'),'POST',{no:true}));if(r){GOALS.one=r;goalsChanged()}},{kind:'quiet'})));
    c.dataset.nomission='ask';return main.append(c);
  }
  if(!bare&&GOALS.offer!==g.id){
    const c=!o.worth?kBar({},kBtn('Let Bento work on this by itself',see,{size:'sm',icon:'sparkles'}))
      // said as it is: with no mission it does the steps of the plan and nobody watches how they go
      :kAsk({title:'No mission is running on this goal',sub:'Bento does '+(o.bento===1?'the one step of the plan that is its own':'the '+o.bento+' steps of the plan that are its own')+', and no more. A mission works on it every day: it checks how things go, decides what is next, and asks before anything leaves this computer.'},[kBtn('Start one',see,{size:'sm',kind:'primary',icon:'sparkles'})]);
    c.dataset.nomission='1';return main.append(c);
  }
  const go=kBtn('Start',startIt,{kind:'primary',icon:'sparkles'});
  go.dataset.goal='start';
  main.append(kCard({selected:true,mark:{icon:'sparkles',tint:GOAL_TINTS[1]},title:bare?'Bento can work out the way there, and do it':'Let Bento get on with it',sub:goalShare(o)},...goalAgree(o),
    kBar({},go,kBtn('Change something first',()=>pursuitNew(g.title,{goal_id:g.id})),bare?kBtn('Only plan the next steps',()=>goalLook(g),{kind:'quiet'}):null)));
}
/* two that look alike and the person said are not: this browser doesn't ask again */
function goalApart(pid,gid,say){const k='goal.apart.'+pid+'.'+gid;try{if(say)localStorage.setItem(k,'1');return localStorage.getItem(k)==='1'}catch(e){return false}}
async function goalTie(gid,pid){
  const r=await goalDo('tie',()=>goalApi(goalUrl(gid,'/mission'),'POST',{tie:pid}));
  if(r){toast('✓ They are one now.');GOALS.id=gid;GOALS.one=r;await pursuitDrawn();goalsChanged()}
}
/* What is being built for it: its projects, and the apps, missions and schedules made for it or for them. */
function goalHas(main,g){
  const rows=belongsRows(g.belongs||{},{tint:goalTint(g)});
  if(!g.belongs)return;
  main.append(kSec({title:'What it has',sub:rows.length?'Made for this goal, here or in its projects.':''},
    rows.length?kList(rows):kText('Nothing has been made for it yet. Ask in its chat for a website, an app or a daily check.'),
    goalLinkBar(g)));
}
function goalWhen(ts){try{return new Date(ts*1000).toLocaleDateString(undefined,{weekday:'short',day:'numeric',month:'short'})}catch(e){return ''}}
function goalProgress(g){
  const i=kInput({type:'number',label:'Where it stands now',placeholder:'Now'});i.step='any';
  const log=()=>{const v=parseFloat(i.value);if(!isFinite(v))return i.focus();kUsed(i);
    goalDo('n',()=>goalApi(goalUrl(g.id,'/progress'),'POST',{now:v})).then(r=>{if(r){toast('✓ '+(r.progress_words||'Noted'));goalsChanged()}})};
  i.addEventListener('keydown',e=>{if(e.key==='Enter')log()});
  return kCard({title:'Where it stands'},kMeter(g.standing.progress||0,g.progress_words),kBar({},i,kBtn('Record it',log)));
}
/* The road: what's done folded into one line, then what's ahead in order. */
function goalRoad(main,g,acts){
  const past=acts.filter(s=>['done','missed','skipped'].includes(s.state)),ahead=acts.filter(s=>['todo','doing'].includes(s.state));
  const parts=[];
  const done=past.filter(s=>s.state!=='skipped');
  if(done.length>2&&!GOALS.past)parts.push({title:kCount(done.length,'step','steps')+' behind you',sub:'The last: '+done[done.length-1].title,state:'done',on:()=>{GOALS.past=true;goalPaint()},label:'Show the steps behind you'});
  else done.forEach(s=>parts.push(goalPart(s,null,()=>goalStepSheet(g,s))));
  const few=GOALS.all===g.id||ahead.length<6?ahead:ahead.slice(0,4);
  few.forEach(s=>parts.push(goalPart(s,null,()=>goalStepSheet(g,s))));
  if(few.length<ahead.length)parts.push({title:kCount(ahead.length-few.length,'step','steps')+' after that',sub:'Show all of them',on:()=>{GOALS.all=g.id;goalPaint()},label:'Show every step ahead'});
  const end=[g.due_words,g.target].filter(Boolean).join(' · ');
  if(parts.length)parts.push({title:g.title,sub:end||'The finish',tint:goalTint(g),state:g.state==='reached'?'done':''});
  const i=kInput({placeholder:'Add a step',label:'Add a step',max:140,enter:()=>add()});
  const d=kInput({type:'date',label:'Its day'});
  const add=()=>{const v=i.value.trim();if(!v)return i.focus();const day=d.value;kUsed(i,d);i.value='';d.value='';
    goalDo('add',()=>goalApi(goalUrl(g.id,'/steps'),'POST',{title:v,due:day})).then(r=>{if(r)goalsChanged()})};
  main.append(kSec({},parts.length?kFlow(parts):null,kCard({sunk:true},kGrid(200,i,d),kBar({},kBtn('Add it',add,{size:'sm',icon:'plus'})))));
}
/* What Bento does about it: its own steps, when it looks, and what it has made. */
function goalDoing(main,g,acts){
  const rows=[{lead:kMark('clock',GOAL_TINTS[1],'sm'),title:g.look_words,sub:g.look==='off'?'':'It checks what was done and what slipped, and changes the plan only when it has to.',
    meta:g.state==='active'?[kBtn(g.looking?'Looking…':'Look now',()=>goalLook(g),{size:'sm',disabled:!!g.looking})]:[]}];
  acts.filter(s=>s.kind==='work').forEach(s=>rows.push({lead:kMark(s.state==='done'?'check':'sparkles',GOAL_TINTS[1],'sm'),title:s.title,
    sub:[goalWho(s),s.state==='todo'?s.wait||s.when:''].filter(Boolean).join(' · '),acts:s.waits?[goalSooner(g,s)]:[],meta:[kChip(s.state==='done'?'Done':s.state==='doing'?'Working on it':'Planned',s.state==='done'?'ok':s.state==='doing'?'acc':'')],
    on:()=>goalStepSheet(g,s)}));
  // an app or a mission made for it is under "What it has", with its project's: only files are said here
  const has=g.belongs||{},listed=m=>m.kind!=='file'&&((m.kind==='app'?has.apps:has.missions)||[]).some(x=>x.id===(m.id||m.name));
  (g.made||[]).filter(m=>!listed(m)).forEach(m=>rows.push({lead:kMark(m.kind==='app'?'grid':m.kind==='mission'?'clock':'k_book',GOAL_TINTS[3],'sm'),title:m.title||m.name||m.path,
    sub:m.kind==='app'?'An app made for this goal':m.kind==='mission'?(m.enabled?'A mission, switched on':'A mission, switched off'):'A file made for this goal',on:()=>goalOpenMade(m)}));
  main.append(kSec({title:'What Bento is doing about it'},kList(rows)));
}
/* a step that waits for its day or for another one, started now because they said so */
function goalSooner(g,s,then){
  const b=kBtn('Start now',()=>{if(then)then();goalStep(g.id,s.id,{action:'now'},'✓ Bento starts on it now.')},{size:'sm',icon:'zap'});b.dataset.sooner=s.id;return b;
}
function goalOpenMade(m){
  if(m.kind==='app')return madeOpenApp(m);
  if(m.kind==='mission')return madeOpenMission(m);
  if(typeof fileOpen==='function')fileOpen(m.path,m.ext);
}
async function goalLook(g){
  const r=await goalDo('look',()=>goalApi(goalUrl(g.id,'/look'),'POST',{}));
  if(r)toast('Bento is looking at the plan. What it says lands in this goal\'s chat.');
  setTimeout(goalLoad,900);
}
async function goalPut(g,patch,said){
  const r=await goalDo('put',()=>goalApi(goalUrl(g.id),'PUT',patch));
  if(r){toast(said||'✓ Saved');goalsChanged()}
  return r;
}
function goalStepSheet(g,s){
  const v={title:s.title,detail:s.detail||'',due:s.due||''},open=['todo','doing'].includes(s.state),work=s.kind==='work';
  const act=(a,extra)=>{sh.close();goalStep(g.id,s.id,{action:a,...(extra||{})})};
  const save=kBtn('Save',async()=>{sh.close();const r=await goalDo('edit',()=>goalApi(goalUrl(g.id,'/steps/'+encodeURIComponent(s.id)),'POST',{edit:v}));if(r){toast('✓ Saved');goalsChanged()}},{kind:'primary'});
  const sh=kSheet({title:work?'Bento\'s step':s.kind==='checkpoint'?'A checkpoint':'A step',sub:work?goalWho(s)+' does this one.'+(s.wait?' '+s.wait+'.':''):'',
    actions:[open?kBtn('Drop it',()=>act('skip'),{kind:'quiet'}):kBtn('Open it again',()=>act('reopen'),{kind:'quiet'}),
      open&&!work?kBtn('I did it',()=>act('done'),{icon:'check'}):null,work&&s.waits?goalSooner(g,s,()=>sh.close()):null,s.mission?kBtn('See the mission',()=>{sh.close();missionOpen(s.mission.id,true)},{icon:'zap'}):null,save].filter(Boolean)},
    s.result?kField('What came back',kWords(s.result)):null,s.note?kText('Your note: '+s.note):null,
    kField('Step',kInput({value:v.title,max:140,on:x=>{v.title=x}})),kField('Detail',kInput({rows:2,value:v.detail,max:600,on:x=>{v.detail=x}})),
    kField('Day',kInput({type:'date',value:v.due,on:x=>{v.due=x}})));
}
function goalEditSheet(g){
  const v={},set=k=>x=>{v[k]=x},cos=(GOALS.d.companies||[]);
  const state=(label,st,said)=>kBtn(label,()=>{sh.close();goalPut(g,{state:st},said)},{size:'sm'});
  const moves=()=>g.mission&&['title','target','due','to_n','unit'].some(k=>k in v);
  const sh=kSheet({title:'Change the goal',sub:g.mission?'Bento works out what that means for each of its missions. One that has to stop or change waits for your yes.':'Change the finish line and Bento looks at the plan again.',
    actions:[kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),kBtn('Save',()=>{sh.close();if(Object.keys(v).length)goalPut(g,v,moves()?'✓ Changed. Bento is working out what that means for its missions.':'')},{kind:'primary'})]},
    kField('Goal',kInput({value:g.title,max:100,on:set('title')})),
    kField('How you\'ll know',kInput({value:g.target,max:200,on:set('target')})),
    g.to_n!=null||g.mission?kGrid(120,kField('Number to reach',kInput({type:'number',value:g.to_n==null?'':g.to_n,on:set('to_n')})),kField('Of what',kInput({value:g.unit||'',max:24,on:set('unit')}))):null,
    kGrid(200,kField('By when',kInput({type:'date',value:g.due,on:set('due')})),
      g.mission?null:kField('Bento looks at it',kSelect([{value:'weekly',label:'Every week'},{value:'daily',label:'Every day'},{value:'off',label:'Never on its own'}],g.look,set('look')))),
    cos.length?kField('Who works on it',kSelect([{value:'',label:'Bento and your own agents'},...cos.map(c=>({value:c.id,label:c.name}))],g.company||'',set('company'))):null,
    kField('Why it matters',kInput({rows:2,value:g.why,max:400,on:set('why')})),
    kSep(),kBar({},g.state==='active'?state('Pause it','paused','Paused. Nothing comes to you until you carry on.'):state('Make it active','active'),
      g.state!=='reached'?state('Reached','reached','✓ Reached. Well done.'):null,
      g.state!=='dropped'?state('Let it go','dropped','Let go. It stays in the list if you want it back.'):null,
      kBtn('Delete',async()=>{sh.close();if(!await osConfirm('Delete “'+g.title+'”?',(goalThinkOpen(g)?'What Bento is doing for it stops, and what it learned goes too. ':'')+'Its plan and history go. Its chat stays in Chat, and missions of your own keep running.'))return;
        if(await goalDo('del',()=>goalApi(goalUrl(g.id),'DELETE'))){toast('✓ Deleted');goalBack();goalsChanged()}},{kind:'danger',size:'sm',icon:'k_trash'})));
}
/* The goal's own chat: made once and moved into each repaint, since making it again replays it. */
function goalChatBox(g){
  if(!g.conversation_id)return kCard({title:'Talk about this goal',sub:'Bento hears the plan and where you are.'},
    kBar({},kBtn('Start the chat',()=>goalDo('chat',()=>goalApi(goalUrl(g.id,'/chat'),'POST',{})).then(goalLoad),{kind:'primary',icon:'k_chat'})));
  if(!GOALS.chatEl||GOALS.chatCid!==g.conversation_id){
    GOALS.chatEl=kChat(goalWin(),g.conversation_id,g.title,620,'Say what you did, or what changed…');GOALS.chatCid=g.conversation_id;
  }
  return GOALS.chatEl;
}

/* ---- outside the app: Home, the phone, an empty chat --------------------------------------- */
/* What a Home shows: today's cards, or with no goal yet one line that asks (until it's sent away). */
function goalHome(max){
  if(typeof GOALS==='undefined'||!GOALS||!GOALS.d||!goalsHere())return null;
  const cards=goalToday(max||1);
  if(cards)return kInline(...cards);
  if(!(GOALS.d.goals||[]).length&&!goalInviteOff())return kInline(kCard({tint:GOAL_TINTS[0],mark:{icon:'k_flag'},title:'What do you want to reach?',
    sub:'Say it once. Bento plans it and brings you the next step.'},
    kBar({},kBtn('Set a goal',()=>goalStartNew(),{kind:'primary'}),kBtn('Not now',()=>{try{localStorage.setItem('goals.invite','0')}catch(e){}goalsElsewhere()},{kind:'quiet'}))));
  return null;
}
function goalsHere(){return typeof zeroAllows!=='function'||zeroAllows('goals')}     // a Zero's goals are on its hub
function goalInviteOff(){try{return localStorage.getItem('goals.invite')==='0'}catch(e){return false}}
function goalHomeKey(){
  if(typeof GOALS==='undefined'||!GOALS||!GOALS.d||!goalsHere())return '';
  return JSON.stringify([(GOALS.d.goals||[]).length?1:goalInviteOff()?2:0,(GOALS.d.due||[]).map(g=>[g.id,g.title,g.left,g.next&&[g.next.id,g.next.when],(g.questions||[]).map(q=>q.id)])]);
}
/* Home was drawn before this file had run: give it today's step once the page has settled. */
setTimeout(()=>{if(goalsHere())goalsList().then(d=>{if(d)goalsElsewhere()})},900);
