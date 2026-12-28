/* ================= A goal Bento works on: its page, and what Bento thinks about it ==========================
   The thinking is the goal's and its missions do what it decides (docs/design/goals-think-missions-do.md). This page reads from
   the top: how far it is, what needs you, what it is doing this minute, the smaller goal it is on with the missions out for it,
   the way there, and beside it what Bento thinks and the goal's own chat. "All of its thinking" (GOALS.view 'mind') opens the
   rest: every look, what it studied, keeps, knows and ran, its limits, and a box to ask it anything. Those parts are drawn by
   14h; one mission is 14i's.

   Nothing is decided here: every answer is a route. Built from the kit: a goal, a belief and a mission's words are words.
   GUI and phone: this. SUI: identical. TUI: `bento goals show|think|change|aim`. */

/* open the rest of its thinking; the goal stays the one that is open */
function goalMind(part){
  if(part)PURSUIT.tab=part;
  if(GOALS.view!=='mind'){GOALS.view='mind';goalPaint()}else goalPaint();
}
function goalThinkOpen(g){return g.mission||g.past||null}

/* ---- the page ---- */
function goalThought(main,g){
  const m=g.mission,s=m.status,on=m.state==='active',talk=goalTalking(g),t0=talk&&ACT[g.conversation_id]?ACT[g.conversation_id].t0/1000:0;
  pursuitTake(m);
  // what they said last comes first, and only one card says it: being read by the chat, or where it is in the thinking
  const said=talk&&!(m.asked&&t0&&m.asked.at>=t0)?goalTalkCard(g):goalAskedCard(m,{actions:on?[goalPause()]:[]}),asks=pursuitAsks(m);
  if(said)main.append(said);
  const one=!!said&&said.dataset.asked!=='chat',held=s.card?goalPulse(g,m,one):null;      // `one`: the card above has Pause already
  if(held)main.append(held);                                  // a permission a mission stands still for comes before a question that can wait
  asks.forEach(a=>main.append(a));
  // the person's own next step: one thing at a time, so it waits behind a question that changes the way there
  const f=g.now||{},yours=!asks.length&&['fit','question','step','checkpoint','empty'].includes(f.kind)&&!(f.step&&f.step.ask)?goalMine(g):null;
  if(yours)main.append(yours);
  if(m.reach&&!(m.waiting||[]).some(a=>(a.sub||'').includes(m.reach.slice(0,80))))main.append(kNote('This looks out of reach. '+m.reach,'warn'));
  if(m.paper)main.append(kBar({},kNote('On paper. Orders are written down and nothing is spent. '+m.paper_words),!m.ready?null:kBtn('Use real money',async()=>{if(await osConfirm('Use real money?','Each order asks you first, until you allow a kind. Practice results stay marked as practice.',{confirmText:'Use real money'}))pursuitDo('real','','\u2713 It uses real money from now on. Each order asks you.')},{size:'sm'})));
  if(m.twin&&!goalApart(m.id,m.twin.id))main.append(kAsk({title:'Is this the same as your goal \u201c'+m.twin.title+'\u201d?',sub:'They become one. It works from that plan and ticks its steps there.'},[kBtn('They\u2019re different',()=>{goalApart(m.id,m.twin.id,true);goalPaint()}),kBtn('Yes, make them one',()=>goalTie(m.twin.id,m.id),{kind:'primary'})]));
  // a mission that waits for a yes comes before the banner that says so: the button is what they came for
  // one card says what is going on: while it does what they just asked, that one
  const theirs=said&&m.asked&&said.dataset.asked===m.asked.state&&(['reading','studying'].includes(s.state)||['working','starting'].includes(m.asked.state)&&['working','thinking'].includes(s.state));
  const shown=s.state==='yes'&&!s.card&&(m.missions||[]).some(x=>x.standing.state==='yes'),told=asks.length&&s.ask&&(m.waiting||[]).some(a=>a.id===s.ask),pulse=theirs||held?null:shown||told?goalQuiet(m,one):goalPulse(g,m,one),   // `told`: the question itself is on the page
    work=goalAtWork(g,m);
  main.append(...(shown?[work,pulse]:s.state==='studying'?[pulse,goalStudying(m),work]:[pulse,work]).filter(Boolean),...[goalTeam(g)].filter(Boolean),goalWay(g,m));
}
function goalPause(){return kBtn('Pause',()=>pursuitDo('pause','','Paused. It does nothing until you say carry on.'),{size:'sm',kind:'quiet',icon:'k_pause'})}
/* the mission above has the question and its buttons, so all that is left to say is what happens meanwhile */
function goalQuiet(m,one){
  const c=kBar({},kText(m.status.also||'Nothing else goes out until you\u2019ve said.'),m.state==='active'&&!one?goalPause():null);c.dataset.pulse=m.status.state;return c;
}
/* what it is doing this minute, in a line, with what stops it and what wakes it */
function goalPulse(g,m,one){
  const s=m.status,[tone,icon]=PURSUIT_NOW[s.state]||PURSUIT_NOW.asleep,on=m.state==='active',nx=s.state==='asleep'?m.next:null;
  // a step a mission may only take with a yes has the approval card every face shows, here where it is said to wait
  const c=kNow({small:true,tone,icon,title:s.title,line:s.line,box:s.card?pursuitCardBox(s.card):null,facts:[s.since&&on?kClock(s.since,s.state==='yes'||s.state==='question'?'Waiting ':'For '):'',s.also,PURSUIT.since&&s.state==='asleep'?'New since you looked: '+PURSUIT.since:''].filter(Boolean),
    actions:[on&&s.state==='asleep'?kBtn('Wake it now',()=>pursuitDo('wake','','It\u2019s looking now.'),{size:'sm'}):null,
      nx&&nx.can&&nx.at?kBtn('Do it now',()=>pursuitDo(nx.yours?'wake':'next-now',nx.title,'It\u2019s on it.'),{size:'sm'}):null,
      on?one?null:goalPause():kBtn('Carry on',()=>pursuitDo('resume','','\u2713 Working again.'),{size:'sm',kind:'primary'})].filter(Boolean),
    track:pursuitTrack(m)});
  c.dataset.pulse=s.state;return c;
}
/* the round it goes: study, think, send missions out, weigh what came back, sleep */
function pursuitTrack(d){
  const s=d.status,at=s.title==='Looking back'?3:s.state==='yes'||s.state==='question'?(d.ready?2:0):(PURSUIT_NOW[s.state]||[])[2];
  return at>=0?['Study','Think','Send out','Look back','Sleep'].map((label,i)=>({label,state:i===at?'now':i<at?'done':''})):[];
}
function goalStudying(m){
  const qs=(m.study||{}).questions||[];
  return qs.length?kCard({eyebrow:'Before it starts',title:'What it\u2019s finding out'},kTrail(qs.map(q=>({what:q.q,who:q.where,detail:'',
    came:q.state==='none'?'Not found, so it works without it.':q.short||'',state:q.state==='doing'?'going':q.state==='none'?'todo':q.state==='done'?'ok':'todo'})),{keep:8})):null;
}
/* the smaller goal it is on, and the missions out for it */
function goalAtWork(g,m){
  const at=(g.aims||[]).find(a=>a.state==='now'),all=m.missions||[],open=all.filter(x=>['yes','working','next'].includes(x.standing.state)),nx=m.next;
  if(!at&&!all.length&&m.status.state==='studying')return null;
  const back=all.filter(x=>!open.includes(x)),rows=[...open,...back.slice(0,2)].map(x=>missionRow(x,m)),off=back.slice(2),short=off.filter(x=>x.standing.tone==='err'||x.standing.tone==='warn').length;
  if(!open.length&&nx&&nx.can&&nx.title)rows.unshift(kRow({lead:kMark('clock',GOAL_TINTS[1],'sm'),title:nx.title,sub:nx.sub,meta:[kChip(nx.yours?'Next, your pick':'Next')],acts:[kBtn('Change it',()=>pursuitNextSheet(m),{size:'sm'})]}));
  // what it is trying to do, said whole: what, when that is done, why now, and what follows
  const why=((open.find(x=>x.why)||{}).why||'').trim(),then=(g.aims||[]).find(a=>a.state==='todo');
  const c=kCard({eyebrow:at?'What it is trying to do now':'What is out for this goal',title:at?at.title:'',sub:at&&at.words||''},
    kLines([at&&at.done_when?'Done when '+pursuitSoft(at.done_when)+'.':'',why?'Why now: '+pursuitSoft(why)+'.':'',then?'After that: '+pursuitSoft(then.title)+'.':'']),
    at&&at.to_n!=null&&at.n!=null?kMeter(at.to_n?Math.min(1,at.n/at.to_n):0,at.words.split(', by')[0]):null,
    rows.length?kList(rows):kText(m.state==='active'?'No mission is out this minute.':'Nothing goes out while it is paused.'),
    off.length?kFold((off.length===1?'One more that came back':off.length+' more that came back')+(short?' ('+short+' not finished)':''),{},kList(off.map(x=>missionRow(x,m)))):null);
  c.dataset.atwork=at?at.id:'';return c;
}
function pursuitSoft(t){t=String(t||'').replace(/\.$/,'');return t.charAt(0).toLowerCase()+t.slice(1)}
/* the smaller goals in order. A tap changes one; adding one is yours to do as well */
function goalWay(g,m){
  const as=g.aims||[],busy=m&&pursuitBusy(m),n=m?(m.missions||[]).filter(x=>x.standing.state==='working').length:0,grew=m&&((m.grow||{}).grew||[])[0];
  if(!as.length&&!m)return kStack();
  const add=kBtn('Add one',()=>goalAimSheet(g),{size:'sm',icon:'plus',kind:'quiet'});add.dataset.aims='add';
  const again=m&&m.state==='active'&&m.ready?kBtn('Rethink it',()=>pursuitDo('rethink','','It\u2019s going over all of it again.'),{size:'sm',icon:'refresh'}):null;if(again)again.dataset.pursuit='rethink';
  const c=kSec({title:'The way there',sub:as.length?(m?'What each one brings back decides what the next one does.':'The smaller goals on the way.'):'Smaller goals show here once it has studied. You can put in your own.',actions:[again,m&&m.ready?kBtn('Change direction',()=>pursuitRedirect('','','',m.id),{size:'sm',kind:'quiet'}):null,add].filter(Boolean)},
    as.length?kCard({},kRoad(as.map(a=>({title:a.title,state:a.state==='todo'?'':a.state,busy:a.state==='now'&&busy?'Being worked on now':'',on:()=>goalAimSheet(g,a),
      sub:a.state==='done'?a.came||'':a.state==='now'&&n?kCount(n,'mission','missions')+' out':a.words||(a.done_when?'Until '+pursuitSoft(a.done_when):'')})))):null,
    grew?kNote(grew.text+' \u00b7 '+jobAgo(grew.at)):null);
  c.dataset.way=as.length;return c;
}
function goalAimSheet(g,a){
  const v={},set=k=>x=>{v[k]=x};
  const send=async(body,said)=>{sh.close();const r=await goalDo('aims',()=>goalApi(goalUrl(g.id,'/aims'),'POST',a?{id:a.id,...body}:body));if(r){toast('\u2713 '+said);GOALS.one=r;goalPaint();goalsChanged()}};
  const name=kInput({value:a?a.title:'',max:80,placeholder:'Fill two try-out evenings',on:set('title')});
  const save=kBtn(a?'Save':'Add it',()=>{if(!a){const t=name.value.trim();if(!t)return name.focus();return send({add:t,done_when:v.done_when||'',due:v.due||'',to_n:v.to_n??'',unit:v.unit||''},'Added. Bento takes it into account now.')}
    if(!Object.keys(v).length)return sh.close();send(v,'Saved. Bento takes it into account now.')},{kind:'primary'});
  const open=a&&a.state!=='done';
  const sh=kSheet({title:a?'A smaller goal':'Add a smaller goal',sub:a?'Change it, and what is out for it is looked at again.':'Something to reach on the way. Bento keeps yours as you say it.',
    actions:[a?kBtn('Take it out',()=>send({drop:true},'Taken out.'),{kind:'quiet'}):kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),open?kBtn('It\u2019s reached',()=>send({done:true},'Reached.'),{icon:'check'}):null,save].filter(Boolean)},
    a&&a.came?kField('What it brought',kWords(a.came,true)):null,
    kField('What to reach',name),kField('Done when',kInput({value:a?a.done_when:'',max:160,placeholder:'20 people have a seat',on:set('done_when')})),
    kGrid(120,kField('Number',kInput({type:'number',value:a&&a.to_n!=null?a.to_n:'',on:set('to_n')})),kField('Of what',kInput({value:a?a.unit:'',max:24,placeholder:'seats',on:set('unit')})),kField('By',kInput({type:'date',value:a?a.due:'',on:set('due')}))),
    open&&a.state!=='now'?kBar({},kBtn('Work on this one now',()=>send({now:true},'It works on this one now.'),{size:'sm'})):null);
}
/* what Bento thinks, in the one thing it is surest of, with the door to all of it */
function goalBelief(g){
  const m=goalThinkOpen(g);if(!m)return null;
  const b=(m.beliefs||[]).filter(x=>x.mark!=='wrong'&&!x.old).sort((x,y)=>(x.source==='you')-(y.source==='you')||y.sure-x.sure)[0];
  const right=b&&b.source!=='you'&&g.state==='active',all=kBtn('All of its thinking',()=>goalMind(),{size:'sm',kind:right?'quiet':''});all.dataset.mind='open';
  if(!b)return kCard({eyebrow:'What Bento thinks',title:m.approach||(m.state==='active'?'It is still finding out.':m.state==='reached'?'How it got there, step by step.':'It never got that far.')},kBar({},all));
  const you=b.source==='you',c=kCard({eyebrow:'What Bento thinks',title:b.text,sub:[you?'You told it this.':b.label+(b.evidence?': '+pursuitSoft(b.evidence):'')+'.',b.wrong_if&&!you?'It changes its mind if '+pursuitSoft(b.wrong_if)+'.':''].filter(Boolean).join(' ')},
    kBar({},!right?null:kBtn('That\u2019s wrong',()=>pursuitBelief({id:b.id,mark:'wrong'},'\u2713 It works as if that isn\u2019t true.'),{size:'sm'}),all));
  c.dataset.belief=b.id;return c;
}

/* ---- all of its thinking ---- */
function goalMindPage(page,g){
  const d=GOALS.mind;
  if(!d||!g||d.goal_id!==g.id)return page.append(kHead({back:{label:'The goal',on:goalMindBack},title:'What Bento thinks'}),kText('Reading\u2026'));
  const tab=PURSUIT.tab||'thinking',open=d.state==='active'||d.state==='paused';
  const main=kStack(kHead({back:{label:g.title,on:goalMindBack},title:'What Bento thinks about it',sub:d.say}),
    kTabs([{id:'thinking',label:'What it thinks'},{id:'research',label:'Research',n:(d.study||{}).all||null},{id:'data',label:'Its data'},{id:'knows',label:'What it knows'},{id:'ran',label:'What it ran'},{id:'plan',label:'Ways and limits'}],tab,pursuitTab),
    ({plan:pursuitPlan,research:pursuitStudy,data:pursuitData,knows:pursuitKnows,ran:pursuitRan}[tab]||pursuitThinks)(d));
  page.append(kAside(main,pursuitSide(d,open),340));
}
function goalMindBack(){GOALS.view='one';goalPaint();goalLoad()}
