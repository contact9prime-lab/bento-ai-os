/* ================= The helping hand on a goal: one next thing, with Bento's part of it done ===============
   agentos/goalguide.py works it out; this draws it, built from the kit and nothing else. Asked for as "what do I
   need to see next and how can AI help … do you want me to pick the name … ask questions, narrow down and help".

   goalNow(g) is the one card at the top of a goal nobody but you works on (goalMine, and with Bento at it 27i puts that card under what it asks): who should do it, a question with what Bento would say, a step
   with something to choose or with everything ready, or that there is nothing for you now. What comes after it is
   said under it, whose turn it is and when. goalNewStage(page) is the way in: a question at a time, ways to choose
   from, then who does it and the plan, folded.

   Every answer is a route the page had or /api/goals/{id}/guide; nothing here decides. Text nodes only: the words
   are a model's. The Goals scene draws the same answer in 01k. GUI: this. TUI: `bento goals`. SUI: this page. */

async function goalGuide(g,body,said){
  const r=await goalDo('guide',()=>goalApi(goalUrl(g.id,'/guide'),'POST',body));if(!r)return null;
  if(said||r.said)toast('✓ '+(said||r.said));
  if(GOALS.id===g.id)GOALS.one=r;
  goalPaint();goalsList(true).then(goalsElsewhere);return r;
}
/* an answer to a question, the goal's own or its mission's: the same card asks both. '' leaves it to Bento */
async function goalAnswer(g,s,text){
  if(!s.ask)return goalStep(g.id,s.id,{action:text?'answer':'skip',note:text});
  const r=await goalDo('answer',()=>pursuitApi('/asks/'+encodeURIComponent(s.ask),'POST',text?{yes:true,text}:{yes:false}));
  if(r){toast('✓ '+(text?'Noted.':'Bento chooses, and says what it chose.'));await goalsChanged()}
}
function goalWhenCap(w){return w?w.charAt(0).toUpperCase()+w.slice(1):''}

/* ---- the one card ---- */
/* What they just asked for, and where it is: read, said back, being done, or the first thing that came of it
   (agentos/pursuitasked.py). It stands above everything else on the goal's page and its mission's. */
var GOAL_ASKED={reading:['busy','sparkles'],heard:['busy','k_chat'],starting:['busy','sparkles'],working:['busy','zap'],done:['done','check'],held:['rest','k_pause']};
function goalAskedCard(m,o){
  const a=m&&m.asked,look=a&&GOAL_ASKED[a.state];if(!look)return null;
  const c=kNow({small:true,tone:look[0],icon:look[1],eyebrow:a.goal?'You changed the goal':'You asked: \u201c'+a.words+'\u201d',title:a.goal&&a.state==='working'?'Its missions follow the change':a.title,line:a.say,facts:a.state==='done'?[]:[kClock(a.since,'For ')],actions:(o&&o.actions)||[],
    box:a.state==='working'&&o&&o.steps?o.steps:null,track:a.track});
  c.dataset.asked=a.state;return c;
}
/* the seconds between sending it and the first word back: its chat is at work on this goal */
function goalTalking(g){return !!(g&&g.conversation_id&&typeof RUNNING!=='undefined'&&RUNNING.has(g.conversation_id))}
function goalTalkCard(g){
  const a=ACT[g.conversation_id],t=actText(g.conversation_id);
  const c=kNow({small:true,tone:'busy',icon:'k_chat',title:'Bento is on what you just said',line:t?t.charAt(0).toUpperCase()+t.slice(1)+'.':'',facts:[kClock((a?a.t0:Date.now())/1000,'For ')]});
  c.dataset.asked='chat';return c;
}
/* Goals itself is doing one of its steps, with nothing thinking about the goal by itself */
function goalBentoNow(g,s){
  const on=(g.steps||[]).filter(x=>x.kind==='work'&&x.state==='doing');
  if(on.length>1)return kCard({big:true,eyebrow:'Nothing for you now',title:'Bento is doing '+(['','','two','three'][on.length]||on.length)+' things at once'},kTrail(on.map(x=>({what:x.title,who:goalWho(x),state:'going'}))));
  const x=on[0]||s;
  if(x&&!on.length)return kCard({big:true,eyebrow:'Nothing for you now',title:'Bento does the next one: '+x.title,sub:[goalWho(x)!=='Bento'?goalWho(x)+' has it':'',x.wait||x.when].filter(Boolean).join('. ')});
  return kCard({big:true,eyebrow:'Nothing for you now',title:x?'Bento is on it: '+x.title:'Bento is on it',sub:x?goalWho(x)!=='Bento'?goalWho(x)+' has it now.':'':g.busy});
}

/* the person's own next thing: who should do it, a question, a step, a checkpoint, or a plan that ran out */
function goalMine(g){
  const f=g.now||{},s=f.step,h=f.help;let c=null;
  if(f.kind==='fit')c=goalFitCard(f.fit,do_=>goalGuide(g,{fit:do_}));
  else if(f.kind==='question')c=goalAskCard(s,h,t=>goalAnswer(g,s,t));
  else if(f.kind==='step')c=goalStepNow(g,s,h);
  else if(f.kind==='checkpoint')c=kCard({selected:true,big:true,eyebrow:'A checkpoint · '+goalWhenCap(s.when),title:s.title,sub:s.detail},
    kBar({},kBtn('Yes',()=>goalStep(g.id,s.id,{action:'answer',note:'Yes'}),{kind:'primary',icon:'check'}),kBtn('Not yet',()=>goalStep(g.id,s.id,{action:'answer',note:'Not yet'}))));
  else if(f.kind==='bento')c=goalBentoNow(g,s);
  // a check on work that isn't done yet is said with its day, and asked then (goalorder.for_you)
  else if(f.kind==='wait')c=kCard({big:true,eyebrow:'Nothing for you now',title:g.busy?'Bento is on it: '+g.busy:'The next one for you is '+s.when,sub:goalWhenCap(s.when)+': '+s.title});
  else if(f.kind==='empty'&&!g.mission)c=kCard({selected:true,big:true,title:'What should happen next?',sub:'The plan has run out. Bento can work out the next stretch from where you are.'},
    kBar({},kBtn('Plan the next steps',()=>goalLook(g),{kind:'primary',icon:'sparkles'})));
  if(c)c.dataset.goalnow=f.kind;
  return c;
}
function goalNow(g){
  const c=goalMine(g),talk=goalTalking(g)?goalTalkCard(g):null,u=goalUses(g);
  return c?kStack(talk,u,c,goalAfter(g.now||{},g.today,g.did_today)):u?kStack(talk,u):talk;
}
/* The services this goal names that its agents can't use: said above everything, each with the way to put it
   right. Its agents work through them, so nothing is offered to do by hand in their place (goaluses.py). */
function goalConnectors(){if(typeof STORE_TAB!=='undefined')STORE_TAB='discover';openApp('store');refreshApp('store')}
function goalUses(g){
  const rows=(g.uses||[]).filter(u=>u.trouble||['signin','missing','off','error','held'].includes(u.state));
  if(!rows.length)return null;
  const s=(g.now||{}).step,open=()=>kBtn('Open Connectors',goalConnectors,{kind:'quiet'});
  const act=u=>u.act==='signin'?kBtn('Sign in to '+u.name,()=>mcpSignIn(u.server),{kind:'primary'})
    :u.act==='connect'?kBtn('Connect '+u.name,()=>mcpConnectCurated(u.registry),{kind:'primary'})
    :u.act==='retry'&&u.trouble&&s&&s.id&&!String(s.id).startsWith('ask:')?kBtn('Try again',()=>goalGuide(g,{step:s.id,again:'Try '+u.name+' again.'},'Bento’s team is trying '+u.name+' again.'),{kind:'primary'}):null;
  const names=rows.map(u=>u.name),list=names.length>1?names.slice(0,-1).join(', ')+' and '+names[names.length-1]:names[0];
  const c=kCard({eyebrow:'Needs you first',title:'Your agents can’t reach '+list,sub:'This goal works through '+(rows.length>1?'them':'it')+'. Put this right and they carry on by themselves.'},
    kList(rows.map(u=>{const b=act(u),o=open();if(b)b.dataset.use=u.act;return kRow({title:u.say,acts:[b,u.act==='signin'||u.act==='connect'?null:o]})})));
  c.dataset.uses=rows.length;return c;
}
/* who looked, and where the figures came from */
function goalReadLine(h){return h&&(h.read||[]).length?kNote((h.by||'Bento')+' read this from '+h.read.join(' and ')+'.','ok'):null}
/* what this leads to, whose turn it is and when */
function goalAfter(f,today,did){
  const rows=(f.after||[]).map((a,i)=>(i?'Then ':'After this, ')+(a.who==='bento'?goalBy(a.by):'you')+': '+a.title+(a.when?', '+a.when:''));
  if(f.more)rows.unshift(f.more===1?'One more thing waits behind this one.':f.more+' more things wait behind this one.');
  // the card itself says what Bento is doing: under it, only what it has done already today
  if(f.kind!=='bento'){if(today)rows.unshift(today)}else if((did||[]).length)rows.unshift('Done today: '+did.slice(0,3).join('; ')+(did.length>3?'; and '+(did.length-3)+' more':'')+'.');
  return rows.length?kLines(rows):null;
}
function goalBy(by){by=String(by||'').replace(/^@/,'');return by?by.charAt(0).toUpperCase()+by.slice(1):'Bento'}
function goalStepNow(g,s,h){
  const day=s.due_now?(s.when&&s.when!=='today'?s.when:'Today'):s.when,eye='Your next step'+(day?' · '+goalWhenCap(day):'');
  const did=kBtn('I did it',()=>goalStep(g.id,s.id,{action:'done'}),{kind:'primary',icon:'check'});did.dataset.goal='did';
  const later=s.due_now?kBtn('Not today',()=>goalStep(g.id,s.id,{action:'move'})):null;
  const other=label=>kBtn(label,()=>goalOther(g,s,!!(h&&h.choose)),{kind:'quiet'});
  if(h&&h.state==='making')return kCard({selected:true,big:true,eyebrow:eye,title:s.title,sub:h.choice?'With “'+h.choice+'”. Bento is getting the rest ready now.':'Bento is doing its part of this first, so what’s left for you is small.'},
    kBar({},kClock(h.since,'At it for '),later));
  if(h&&h.choose){
    const ch=h.choose,p=ch.options[ch.pick],take=kBtn('Go with '+p.title,()=>goalGuide(g,{step:s.id,choose:p.title},p.title+'. Bento gets the rest ready with it.'),{kind:'primary',icon:'check'});take.dataset.goal='take';
    return kCard({selected:true,big:true,eyebrow:eye,title:ch.ask,sub:s.title+(h.say?'. '+h.say:'')},
      kChoices([p,...ch.options.filter(o=>o!==p)].map((o,i)=>({value:o.title,title:o.title,sub:o.why,eyebrow:i?'Or':'Bento’s pick'})),p.title,v=>goalGuide(g,{step:s.id,choose:v},v+'. Bento gets the rest ready with it.'),210),
      ch.because?kText('Why '+p.title+': '+ch.because):null,kBar({},take,other('None of these'),later));
  }
  const tell=h&&h.tell?kInput({label:h.tell,placeholder:'Your answer',max:900,rows:2}):null;
  if(tell)did.onclick=()=>{kUsed(tell);goalStep(g.id,s.id,{action:'done',note:tell.value.trim()})};
  if(h&&(h.ready&&h.ready.length||h.yours&&h.yours.length))return kCard({selected:true,big:true,eyebrow:eye,title:s.title,sub:h.say},
    h.choice?kBar({},kChip(h.choice,'ok')):null,goalReadLine(h),
    (h.ready||[]).length?kSec({title:'Ready for you'},...h.ready.map((r,i)=>kCopy(r.title,r.text,h.ready.length===1||!i&&r.text.length<400))):null,
    (h.yours||[]).length?kSec({title:'Left for you'+(h.minutes?', about '+(h.minutes===1?'a minute':h.minutes<90?h.minutes+' minutes':Math.round(h.minutes/60)+' hours'):'')},
      kTrail(h.yours.map(y=>({what:y.text,detail:y.link?kLink(y.link.replace(/^https:\/\//,'').replace(/\/$/,''),y.link):'',state:'todo'})),{keep:8})):null,
    tell?kField(h.tell,tell):null,kBar({},did,later,other('Change something')),h.then?kText('When you’ve done it: '+h.then):null);
  return kCard({selected:true,big:true,eyebrow:eye,title:s.title,sub:(h&&h.say)||s.detail},goalReadLine(h),kBar({},did,later,kBtn('Help me with this',()=>goalOther(g,s,false),{icon:'sparkles'})));
}
/* what they'd have instead, in their words: Bento looks at the same step again */
function goalOther(g,s,none){
  const i=kInput({rows:3,max:300,label:'What you would like',placeholder:none?'Shorter, and easy to say in Hindi too':'I already have an account. Write the text in Hindi.'});
  const go=()=>{sh.close();goalGuide(g,{step:s.id,again:i.value.trim()},'Bento is looking at it again.')};
  const sh=kSheet({title:none?'What would suit you better?':'What would help?',sub:none?'Say what was wrong with these, or leave it empty for other ideas.':'Bento does this step’s part again with what you say.',
    actions:[kBtn('Cancel',()=>sh.close(),{kind:'quiet'}),kBtn(none?'Show me others':'Do it again',go,{kind:'primary'})]},i);
}
/* a question, with what Bento would say and why. `send('')` leaves it to Bento */
function goalAskCard(s,h,send,n){
  const making=h&&h.state==='making',say=h&&h.advice||'',opts=(s.options||[]).length?s.options:(h&&h.options)||[];
  const i=kInput({placeholder:opts.length?'Or say it your way':'Your answer',label:s.title,max:400,enter:v=>{if(v.trim()){kUsed(i);send(v.trim())}}});
  const c=kCard({selected:true,big:true,eyebrow:n||'Bento needs to know',title:s.title,sub:s.detail},
    opts.length?kBar({},...opts.map(o=>{const b=kBtn(o,()=>send(o),{kind:o===say?'primary':''});b.dataset.answer=o;return b})):null,
    say?kText((opts.includes(say)?'Bento would say “'+say+'”':'Bento would say: '+say)+(h.because?'. '+h.because:'.')):h&&h.because?kText(h.because):making?kText('Bento is thinking about what it would say.'):null,
    i,kBar({},kBtn('Answer',()=>{const v=i.value.trim();if(!v)return i.focus();kUsed(i);send(v)},opts.length?{}:{kind:'primary'}),
      kBtn('You choose',()=>send(say&&!s.ask?say+' (Bento’s choice)':say),{kind:'quiet',icon:'sparkles'})));
  return c;
}
/* who should do it: Bento's judgement, the person's word */
function goalFitCard(f,go,did){
  const yes=f.verdict==='new'?kBtn('Make '+f.name,()=>go('new'),{kind:did&&did!=='new'?'':'primary',icon:'plus'}):kBtn(f.missing.length===1?'Add them':'Add these '+f.missing.length,()=>go('add'),{kind:did&&did!=='add'?'':'primary',icon:'plus'});
  yes.dataset.fit='yes';
  const keep=f.company_name?kBtn('Use '+f.company_name+' as it is',()=>go('keep'),{kind:did==='keep'?'primary':''}):null,alone=kBtn('Just me and Bento',()=>go('alone'),{kind:did==='alone'?'primary':'quiet'});
  return kCard({selected:true,big:true,eyebrow:'Who should do this?',title:f.say,sub:f.why},
    f.missing.length?kTrail(f.missing.map(m=>({what:m.title,who:m.department,detail:m.does,state:'todo'})),{keep:4}):null,
    f.verdict==='new'&&f.about?kText(f.name+': '+f.about+(/[.!?]$/.test(f.about)?'':'.')):null,kBar({},yes,keep,alone));
}

/* ---- everything else about a goal, one part at a time ---- */
function goalTab(t){GOALS.tab=t;goalPaint()}
function goalParts(g,acts){
  // what it has is on the shelf under the title (27j): here is the plan and how it is going
  const m=g.mission||g.past,steps=acts.length>0||!m,shelf=!!goalShelf(g),box=kStack(),left=acts.filter(s=>['todo','doing'].includes(s.state)).length,work=acts.filter(s=>s.kind==='work'&&['todo','doing'].includes(s.state)).length;
  // a goal Bento works on: what it does now, the way there and who is on it are parts too, one at a time under the card that says where it stands
  const live=g.mission,team=live?goalTeam(g):null,out=live?(live.missions||[]).filter(x=>['yes','working','next'].includes(x.standing.state)).length:0;
  // the way there carries its missions (27i goalWay): one part, so a mission is always seen under the smaller goal it is for
  const tabs=[live?{id:'way',label:'Way and missions',n:out||null}:null,team?{id:'who',label:'Who is on it',n:+team.dataset.team||null}:null,steps?{id:'plan',label:m?'The steps':'The plan',n:left||null}:null,m?null:{id:'bento',label:'What Bento does',n:work||null},shelf?null:{id:'has',label:'What it has'},{id:'how',label:'How it’s going'}].filter(Boolean),tab=tabs.some(x=>x.id===GOALS.tab)?GOALS.tab:tabs[0].id;
  if(tabs.length>1)box.append(kTabs(tabs,tab,goalTab));
  if(tab==='way')box.append(...[live.status.state==='studying'?goalStudying(live):null,goalWay(g,live)].filter(Boolean));
  else if(tab==='who')box.append(team);
  else if(tab==='bento')goalDoing(box,g,acts);
  else if(tab==='has')goalHas(box,g);
  else if(tab==='how'){
    if(m&&(m.points||[]).length>1)box.append(pursuitCourse(m));
    if(g.to_n!=null)box.append(goalProgress(g));
    const t=g.thought;if(t)box.append(kSec({title:'Its picture'},kText(t.idea),kLines([t.one,t.now,t.change]),
      kBar({},...t.others.map(k=>kBtn('Show it as '+GB_THINGS[k].toLowerCase(),()=>goalSeen(g,k),{size:'sm'})),kSelect(Object.keys(GB_THINGS).map(k=>({value:k,label:GB_THINGS[k]})),t.thing,k=>goalSeen(g,k)))));
    if((g.log||[]).length)box.append(kSec({title:'What changed'},kList(g.log.slice(0,GOALS.more?40:8).map(l=>({title:l.text,sub:goalWhen(l.at)+(l.who&&l.who!=='you'?' · '+l.who:'')}))),
      g.log.length>8&&!GOALS.more?kBar({},kBtn('Show more',()=>{GOALS.more=true;goalPaint()},{kind:'quiet',size:'sm'})):null));
  }else goalRoad(box,g,acts);
  return box;
}

async function goalSeen(g,thing){const r=await goalDo('thing',()=>goalApi('/api/box/thing','PUT',{ref:'goal:'+g.id,thing}));if(r){toast('✓ '+GB_THINGS[thing]+' it is.');goalLoad()}}

/* ---- a new goal: narrowed down before it is planned ---- */
function goalSaid(){const d=GOALS.ask;return d?d.ask.map((q,i)=>({q:q.q,a:(d.got[i]||'').trim()})):undefined}
function goalNewStage(page){
  const a=GOALS.ask,w=GOALS.ways;
  if(a&&!w&&a.at<a.ask.length){
    const q=a.ask[a.at],on=v=>{a.got[a.at]=v||(q.pick>=0?q.choices[q.pick]+' (Bento’s choice)':'');a.at++;if(a.at<a.ask.length)goalPaint();else goalMakeDraft()};
    page.append(goalAskCard({title:q.q,detail:q.why,options:q.choices},{advice:q.pick>=0?q.choices[q.pick]:'',because:q.because},on,a.ask.length>1?'Question '+(a.at+1)+' of '+a.ask.length:'One question first'));
    page.append(kBar({},a.at?kBtn('Back',()=>{a.at--;goalPaint()},{kind:'quiet',size:'sm',icon:'arrowLeft'}):null,kBtn('Skip the questions and plan it',()=>{a.at=a.ask.length;a.straight=true;goalMakeDraft()},{kind:'quiet',size:'sm'})));
    return true;
  }
  if(w&&!w.took){
    if(w.honest)page.append(kNote(w.honest,'warn'));
    const first=[w.pick,...w.ways.map((x,i)=>i).filter(i=>i!==w.pick)];
    page.append(kGrid(300,...first.map(i=>{const x=w.ways[i];
      const b=kBtn(i===w.pick?'Go with this one':'Choose this',()=>{w.took=x.title+': '+x.how;goalMakeDraft()},{kind:i===w.pick?'primary':''});b.dataset.way=i;
      return kCard({selected:i===w.pick,eyebrow:i===w.pick?'Bento’s pick':'Or',title:x.title,sub:x.how},
        kLines([x.needs?'It needs: '+x.needs:'',x.could?'It could bring: '+x.could:'',x.risk?'What can go wrong: '+x.risk:'']),kBar({},b))})));
    if(w.because)page.append(kText('Why Bento would take “'+w.ways[w.pick].title+'”: '+w.because));
    const i=kInput({label:'Another way',placeholder:'Or say the way you have in mind',max:300,enter:v=>{if(v.trim()){w.took=v.trim();goalMakeDraft()}}});
    page.append(i);return true;
  }
  return false;
}
/* the plan, said short: who does it, the first thing for them and for Bento, and the rest folded */
function goalPlanShort(page,d){
  const steps=d.plan||[],mine=steps.find(s=>s.kind==='step'),bento=steps.find(s=>s.kind==='work'),f=d.fit;
  page.append(kCard({title:d.title,sub:d.target,mark:{icon:'k_flag',tint:GOAL_TINTS[0]}},kLines([
    mine?'First for you'+(mine.when?', '+mine.when:'')+': '+mine.title:'',bento?'Bento starts with: '+bento.title:'',d.due_words?'By '+d.due_words:''])));
  if(f&&f.verdict!=='can'&&f.verdict!=='you'&&!d.fit_did)page.append(goalFitCard(f,do_=>{d.fit_do=do_;d.fit_did=true;if(do_==='alone'){d.company='none';d.company_name=''}goalPaint()},''));
  else if(f)page.append(kNote({add:f.missing.map(m=>m.title).join(', ')+' joins '+f.company_name+' when you keep it.',new:f.name+' is made when you keep it.',keep:f.company_name+' does it as it is.',alone:'You and Bento do this one.'}[d.fit_do]||[f.say,f.why].filter(Boolean).join(' '),'ok'));
}
