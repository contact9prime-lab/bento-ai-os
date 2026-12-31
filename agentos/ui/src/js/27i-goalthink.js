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
/* Now: what it is doing this minute, the one thing that waits for the person, and what is out. Everything else is a tab of its
   own (27h goalParts). */
function goalThought(main,g){
  const m=g.mission,s=m.status,talk=goalTalking(g),t0=talk&&ACT[g.conversation_id]?ACT[g.conversation_id].t0/1000:0;
  // what it waits for is answered in the card that says it waits: the question isn't said twice, and the button is where the eye is
  const asks=pursuitAsks(m),i=s.ask&&!s.card?asks.findIndex(n=>n.dataset&&n.dataset.ask===s.ask):-1,inside=i>=0?asks.splice(i,1)[0]:s.ask&&!s.card&&asks.length===1?asks.pop():null;
  main.append(goalPulse(g,m,inside));
  // what they said last, and only one card says it: being read by the chat, or where it is in the thinking
  const said=talk&&!(m.asked&&t0&&m.asked.at>=t0)?goalTalkCard(g):goalAskedCard(m,{});
  if(said)main.append(said);
  asks.forEach(a=>main.append(a));
  // the person's own next step: one thing at a time, so it waits behind a question that changes the way there
  const f=g.now||{},yours=!asks.length&&['fit','question','step','checkpoint','empty'].includes(f.kind)&&!(f.step&&f.step.ask)?goalMine(g):null;
  if(yours)main.append(yours);
  const it=goalOnNow(g,m);if(it)main.append(it);
  if(!inside&&!asks.length&&!s.card){const p=goalPaper(m);if(p)main.append(p)}
  if(m.twin&&!goalApart(m.id,m.twin.id))main.append(kAsk({title:'Is this the same as your goal \u201c'+m.twin.title+'\u201d?',sub:'They become one. It works from that plan and ticks its steps there.'},[kBtn('They\u2019re different',()=>{goalApart(m.id,m.twin.id,true);goalPaint()}),kBtn('Yes, make them one',()=>goalTie(m.twin.id,m.id),{kind:'primary'})]));
}
/* what is out this minute and what comes next, in one short list: the smaller goal it is for is the heading */
function goalOnNow(g,m){
  const a=(g.aims||[]).find(x=>x.state==='now'),here=goalYesHere(m),out=goalOut(m).filter(x=>!here||x.id!==here.x.id),nx=m.next,rows=out.slice(0,4).map(x=>missionRow(x,m));
  if(!out.length&&nx&&nx.can&&nx.title)rows.push(kRow({lead:kMark('clock',GOAL_TINTS[1],'sm'),title:nx.title,sub:nx.sub,meta:[kChip(nx.yours?'Next, your pick':'Next')],acts:[kBtn('Change it',()=>pursuitNextSheet(m),{size:'sm'})]}));
  if(!rows.length)return null;
  const c=kSec({title:a?a.title:out.length?'Out now':'What comes next',sub:a?'What it is working towards now.':'',actions:[kBtn('The way there',()=>goalTab('way'),{size:'sm',kind:'quiet'})]},kList(rows));
  c.dataset.onnow=out.length;return c;
}
function goalPaper(m){
  return m.paper?kBar({},kNote('On paper. Orders are written down and nothing is spent. '+m.paper_words),!m.ready?null:kBtn('Use real money',async()=>{if(await osConfirm('Use real money?','Each order asks you first, until you allow a kind. Practice results stay marked as practice.',{confirmText:'Use real money'}))pursuitDo('real','','It asks you before each order.')},{size:'sm',kind:'quiet'})):null;
}
function goalLimitsBtn(m){const b=kBtn('Limits',()=>goalLimits(m),{size:'sm',kind:'quiet'});b.dataset.limit='open';return b}
function goalAllInBtn(m){const a=m.allin||{},b=kBtn(a.on?(a.watching?'All in \u00b7 keeping watch':'All in'):'Go all in',()=>goalAllIn(m),{size:'sm',icon:a.on?'check':'zap'});b.dataset.allin='open';b.setAttribute('aria-pressed',!!a.on);return b}
function goalPause(){return kBtn('Pause',()=>pursuitDo('pause','','Paused. It does nothing until you say carry on.'),{size:'sm',kind:'quiet',icon:'k_pause'})}
/* a button on something that holds it up goes to the thing: the question on this page, its limits, the mission, the research */
function goalHeldGo(g,m,h){
  const a=h.go;if(!a)return null;
  const find=()=>{const r=goalRoot();return r&&(r.querySelector('[data-ask="'+a.arg+'"]')||(a.at?r.querySelector('[data-onnow] [data-mission="'+a.at+'"],[data-atwork] [data-mission="'+a.at+'"]'):null))};
  const on={resume:()=>pursuitDo('resume','','\u2713 Working again.'),limits:()=>goalLimits(m),allin:()=>goalAllIn(m),research:()=>goalTab('study'),mission:()=>missionOpen(a.arg,true),
    ask:()=>{if(kSeek(find()))return;PURSUIT.asks=m.id;GOALS.tab='now';goalPaint();if(kSeek(find()))return;GOALS.tab='way';GOALS.stop='';goalPaint();kSeek(find())}}[a.do];
  return on?kBtn(a.label,on,{size:'sm',kind:h.tone==='warn'?'':'quiet'}):null;
}
/* where it stands: what it is doing this minute, and what holds it up */
function goalPulse(g,m,inside){
  const s=m.status,st=m.stands||{},[tone,icon]=PURSUIT_NOW[s.state]||PURSUIT_NOW.asleep,on=m.state==='active',nx=s.state==='asleep'?m.next:null;
  // what the title already says isn't said again underneath: the question it waits on, the yes whose card is in this box
  const mine=h=>h.go&&h.go.do==='ask'&&h.go.arg===s.ask,rows=(st.held||[]).filter(h=>!(h.id==='yes'&&s.card)&&!mine(h)&&!(h.id==='paused'&&s.state==='paused'));
  // a yes a mission waits for is given right here, beside the words that say it waits, with the mission it is for
  const far=!s.card&&!(inside&&inside.dataset&&inside.dataset.ask===s.ask)?(st.held||[]).find(mine):null,yes=far?goalYesHere(m):null,see=far&&!yes?goalHeldGo(g,m,far):null;if(see)see.dataset.held='see';
  const held=kHolds(rows.map(h=>({id:h.id,tone:h.tone,words:h.words,when:h.since?kClock(h.since,'For '):null,btn:goalHeldGo(g,m,h)})),{clear:rows.length===(st.held||[]).length?st.clear:'',more:st.more});
  // the missions that are out are listed right under this card (goalOnNow): the line only counts them
  const outs=goalOut(m),many=/^\d+ missions are out: /.test(s.line||'');
  // a step a mission may only take with a yes has the approval card every face shows, here where it is said to wait
  const c=kNow({small:true,tone,icon,title:s.title,line:yes?'\u201c'+yes.x.title+'\u201d: '+s.line:inside?'':many&&outs.length?outs.length+' missions are out for this goal.':s.line,links:yes?kLinks('',[kInLink('Open this mission',()=>missionOpen(yes.x.id,true),'What it was sent to do, and what it did')]):null,box:s.card?pursuitCardBox(s.card):inside||null,facts:[s.since&&on?kClock(s.since,s.state==='yes'||s.state==='question'?'Waiting ':'For '):'',s.also,PURSUIT.since&&s.state==='asleep'?'New since you looked: '+PURSUIT.since:''].filter(Boolean),
    actions:[...(yes?pursuitYes(yes.ask,true):[]),see,on&&s.state==='asleep'?kBtn('Wake it now',()=>pursuitDo('wake','','It\u2019s looking now.'),{size:'sm'}):null,
      nx&&nx.can&&nx.at?kBtn('Do it now',()=>pursuitDo(nx.yours?'wake':'next-now',nx.title,'It\u2019s on it.'),{size:'sm'}):null,
      on&&m.limits?goalLimitsBtn(m):null,on?goalPause():m.state==='paused'?kBtn('Carry on',()=>pursuitDo('resume','','\u2713 Working again.'),{size:'sm',kind:'primary'}):null].filter(Boolean),held});
  c.dataset.pulse=s.state;if(yes)c.dataset.ask=yes.ask.id;return c;
}
/* the yes the goal waits for, when it is one of its missions': {ask, x: the mission} */
function goalYesHere(m){
  const id=m.status.ask,ask=id&&(m.waiting||[]).find(a=>a.id===id&&a.kind!=='question'),x=ask&&goalOut(m).find(v=>(v.asks||[]).includes(id));
  return x?{ask,x}:null;
}
/* where it is in the round it goes: 0 study, 1 think, 2 send missions out, 3 look back, 4 sleep, -1 at none */
function pursuitAt(d){const s=d.status;return s.title==='Looking back'?3:s.state==='yes'||s.state==='question'?(d.ready?2:0):(PURSUIT_NOW[s.state]||[])[2]??-1}
/* One smaller goal and what was sent for it: out now, waiting for a yes, and what came back. The one being worked on also
   shows whatever else is out, so nothing that is out is ever off the page. `a` is null before there are smaller goals */
function goalStop(g,m,a){
  const as=g.aims||[],all=m.missions||[],sent=m.sent||all,now=!a||a.state==='now',nx=m.next;
  if(!a&&!all.length&&m.status.state==='studying')return null;
  const mine=a?sent.filter(x=>x.aim&&x.aim.id===a.id):[],list=now?[...all,...mine.filter(x=>!all.some(y=>y.id===x.id))]:mine;
  const open=list.filter(x=>['yes','working','next'].includes(x.standing.state)),back=list.filter(x=>!open.includes(x)),keep=now?2:4;
  const rows=[...open,...back.slice(0,keep)].map(x=>missionRow(x,m)),off=back.slice(keep),short=off.filter(x=>x.standing.tone==='err'||x.standing.tone==='warn').length;
  if(now&&!open.length&&nx&&nx.can&&nx.title)rows.unshift(kRow({lead:kMark('clock',GOAL_TINTS[1],'sm'),title:nx.title,sub:nx.sub,meta:[kChip(nx.yours?'Next, your pick':'Next')],acts:[kBtn('Change it',()=>pursuitNextSheet(m),{size:'sm'})]}));
  // what it is trying to do, said whole: what, when that is done, why now, and what follows
  const why=now?((open.find(x=>x.why)||{}).why||'').trim():'',i=a?as.indexOf(a):-1,then=now?as.find(x=>x.state==='todo'):null,first=a&&a.state==='todo'?as.slice(0,i).find(x=>x.state!=='done'):null;
  const none=!a||a.state==='now'?(m.state==='active'?'No mission is out this minute.':'Nothing goes out while it is paused.'):a.state==='done'?'What was sent for it is no longer kept.':'Nothing has been sent for this yet.';
  const c=kCard({eyebrow:!a?'What is out for this goal':a.state==='now'?'What it is trying to do now':a.state==='done'?'Reached':'Later on the way',title:a?a.title:'',sub:a&&a.words||''},
    kLines([a&&a.done_when?(a.state==='done'?'It was done when ':'Done when ')+pursuitSoft(a.done_when)+'.':'',a&&a.state==='done'&&a.came?'What came of it: '+pursuitSoft(a.came)+'.':'',
      why?'Why now: '+pursuitSoft(why)+'.':'',then?'After that: '+pursuitSoft(then.title)+'.':'',first?'It comes after \u201c'+first.title+'\u201d.':'']),
    a&&a.state!=='done'&&a.to_n!=null&&a.n!=null?kMeter(a.to_n?Math.min(1,a.n/a.to_n):0,a.words.split(', by')[0]):null,
    rows.length?kStack(a?kText(a.state==='now'?'Its missions':'The missions sent for it',true):null,kList(rows)):kText(none),
    off.length?kFold((off.length===1?'One more that came back':off.length+' more that came back')+(short?' ('+short+' not finished)':''),{},kList(off.map(x=>missionRow(x,m)))):null,
    a?kBar({},kBtn('Change this smaller goal',()=>goalAimSheet(g,a),{size:'sm',kind:'quiet',icon:'k_edit'})):null);
  c.dataset.atwork=a?a.id:'';c.dataset.stop=a?a.state:'';return c;
}
function pursuitSoft(t){t=String(t||'').replace(/\.$/,'');return t.charAt(0).toLowerCase()+t.slice(1)}
/* The way there, and what was sent for each part of it. The smaller goals are a road; the one picked says what it is for and
   lists its missions. So a mission is never seen without the smaller goal it hangs from, and a smaller goal never without
   what was done for it. It opens on the one being worked on; a mission's page comes back to its own (GOALS.stop).
   On a goal Bento isn't working on there are no missions, and a tap changes the smaller goal as before. */
function goalStopAt(g){const as=g.aims||[];return as.find(a=>a.id===GOALS.stop)||as.find(a=>a.state==='now')||null}
function goalWay(g,m){
  const as=g.aims||[],busy=m&&pursuitBusy(m),grew=m&&((m.grow||{}).grew||[])[0];
  if(!as.length&&!m)return kStack();
  const at=m?goalStopAt(g):null,sent=m?(m.sent||m.missions||[]):[],of=a=>sent.filter(x=>x.aim&&x.aim.id===a.id),out=a=>of(a).filter(x=>['working','yes','next'].includes(x.standing.state)).length;
  const add=kBtn('Add one',()=>goalAimSheet(g),{size:'sm',icon:'plus',kind:'quiet'});add.dataset.aims='add';
  const again=m&&m.state==='active'&&m.ready?kBtn('Rethink it',()=>pursuitDo('rethink','','It\u2019s going over all of it again.'),{size:'sm',icon:'refresh'}):null;if(again)again.dataset.pursuit='rethink';
  const c=kSec({title:'The way there',sub:as.length?(m?'Each smaller goal, and the missions sent for it. Pick one to see them.':'The smaller goals on the way.'):'Smaller goals show here once it has studied. You can put in your own.',actions:[again,m&&m.ready?kBtn('Change direction',()=>pursuitRedirect('','','',m.id),{size:'sm',kind:'quiet'}):null,add].filter(Boolean)},
    as.length?kCard({},kRoad(as.map(a=>({title:a.title,state:a.state==='todo'?'':a.state,busy:a.state==='now'&&busy?'Being worked on now':'',
      ...(m?{picked:!!at&&at.id===a.id,label:'Show what was sent for \u201c'+a.title+'\u201d',on:()=>{GOALS.stop=a.id;goalPaint()}}:{on:()=>goalAimSheet(g,a)}),
      sub:a.state==='done'?a.came||(of(a).length?kCount(of(a).length,'mission','missions')+' came back':''):a.state==='now'&&out(a)?kCount(out(a),'mission','missions')+' out':a.words||(a.done_when?'Until '+pursuitSoft(a.done_when):'')})))):null,
    m?goalStop(g,m,at):null,
    grew?kNote(grew.text+' \u00b7 '+jobAgo(grew.at)):null);
  c.dataset.way=as.length;return c;
}
/* one of its missions, in the goal's own window: the same page as in Missions, beside the goal's chat, and Back is the goal */
function goalMissionPage(page,g){
  const d=GOALS.md,ok=g&&!g.error;
  if(!d||d.id!==GOALS.mid||!ok)return page.append(kHead({back:{label:ok?g.title:'The goal',on:()=>goalMissionBack()},title:'Mission'}),kText('Reading\u2026'));
  const main=missionPage(d,{here:true,back:{label:g.title,on:()=>goalMissionBack()},toGoal:aim=>goalMissionBack(aim||'')});
  main.dataset.inGoal=g.id;page.append(kBeside(main,goalChatBox(g),goalPaint));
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
