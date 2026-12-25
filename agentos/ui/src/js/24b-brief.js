/* ================= the Brief: what the missions produced, as things to act on =================
   One living page per day (agentos/brief.py): the items every mission wrote —
   needs you / decide / FYI / done for you — each with hands. Done and Later are
   one tap; a decision's choices are buttons and the answer is handed back to the
   agent as a turn; a draft can be sent through the gate, as you, so it asks.
   A mission's next run updates its items rather than adding twins, and an item
   marked done stays done.

   Faces — GUI: this window, and the home scene's line ("2 need you"). Phone: the
   same page as a stack, one item per screen, tap targets at --tap. Telegram: the
   digest with buttons (telegram.py). Voice: "Read it" speaks the headline and the
   items that need you. TUI: `bento brief`.
   `var`, not `let` (the bundle's TDZ trap) — and the home scene (01b) calls
   briefLoad() before this file has run, so the state is created by whichever
   side gets there first and never re-created: `var BRIEF={…}` here would have
   thrown inside the early call and then wiped the page it loaded. */
var BRIEF=(typeof BRIEF==='object'&&BRIEF)||{page:null,i:0,busy:false};

async function briefLoad(){
  if(!BRIEF)BRIEF={page:null,i:0,busy:false};
  try{BRIEF.page=await (await fetch('/api/brief')).json()}catch(e){BRIEF.page=null}
  return BRIEF.page;
}
function briefGoal(gid){if(typeof goalOpen==='function')goalOpen(gid)}
function briefHeadline(){return (BRIEF.page&&BRIEF.page.headline)||''}

/* One item as a card: what it is, what it says, and its hands. Every word is a text node. */
var BRIEF_KIND={needs_you:['Needs you','acc'],decide:['Decide','warn'],fyi:['Good to know',''],done:['Done for you','ok']};
function briefCard(it,alone){
  const src=it.source||{},open=it.state==='open'||it.state==='later',goal=src.type==='goal';
  const k=BRIEF_KIND[it.kind]||[it.kind,''],twins=(it.twins||[]).length;
  const act=(label,...a)=>kBtn(label,()=>briefAct(it.id,...a),{size:'sm'});
  const hands=[];
  if(open&&it.kind==='decide')(it.options||[]).forEach(o=>hands.push(act(o,'decide',o)));
  // a goal's question is answered on the goal: Done would say it was, with no answer
  else if(open&&goal&&String(it.key||'').startsWith('goalq:'))hands.push(kBtn('Answer it',()=>briefGoal(src.goal),{size:'sm'}),act('Later','later'));
  else if(open){const step=goal&&it.kind==='needs_you';hands.push(act(step?'I did it':'Done','done'),act(step?'Not today':'Later','later'))}
  else hands.push(kChip(it.state==='decided'?'You chose: '+(it.decision||''):'Handled','ok'),act('Reopen','reopen'));
  if(it.draft&&open)hands.push(kBtn('Send the draft…',()=>briefSend(it.id),{size:'sm',title:'It goes as you, and asks first'}));
  if(src.type==='mail'&&src.ref)hands.push(kBtn('Open the mail',()=>briefOpenMail(src.ref),{size:'sm',kind:'quiet'}));
  if(goal&&src.goal)hands.push(kBtn('Open the goal',()=>briefGoal(src.goal),{size:'sm',kind:'quiet'}));
  // an item Bento filed about itself (selfcheck.py) carries the place that fixes it
  if(src.place&&!goal&&open&&typeof selfGo==='function')hands.push(kBtn('Open it',()=>selfGo(src.place),{size:'sm'}));
  if(src.type==='report'&&src.ref)hands.push(kBtn('Open the report',()=>openApp('files'),{size:'sm',kind:'quiet'}));
  if(it.answer_cid)hands.push(kBtn('The reply',()=>{openApp('chat');setTimeout(()=>openConv(it.answer_cid),500)},{size:'sm'}));
  const body=it.body||'',long=body.length>220;
  const c=kCard({title:it.title,sub:[it.who,it.due?'by '+it.due:'',(it.source||{}).type==='mission'?'':it.mission].filter(Boolean).join(' · '),side:alone||twins?kChip((alone?k[0]:'')+(twins?(alone?' ':'')+'×'+(twins+1):''),k[1]):null},
    body?kWords(long?body.slice(0,200).trim()+'…':body,true):null,
    long?kFold('Read all of it',{},kWords(body,true)):null,
    it.draft?kFold('The draft',{},kWords(it.draft)):null,
    it.state==='decided'&&!it.answer_cid?kNote(agentName()+' is writing the reply. It lands here.'):null,
    kBar({},hands));
  c.dataset.item=it.id;
  return c;
}

async function renderBrief(body){
  // Suggested and How I'm doing are tabs of this app (24bb-selfloop.js)
  if(BRIEF.tab&&BRIEF.tab!=='today')return selfRender(body);
  if(!BRIEF.page)body.replaceChildren(kRoot(kPage({},kText('Reading…'))));
  await briefLoad();
  const pg=BRIEF.page;
  if(BRIEF.tab&&BRIEF.tab!=='today')return;        // a tab was chosen while this was being read
  if(!pg)return body.replaceChildren(kRoot(kPage({},kEmpty({icon:'inbox',title:'The Brief couldn’t be read',body:'Bento didn’t answer.',action:kBtn('Try again',()=>refreshApp('brief'))}))));
  const day=new Date(pg.day+'T12:00:00').toLocaleDateString(undefined,{weekday:'long',day:'numeric',month:'long'});
  // a decision stays in view after it is made: the reply lands where the question
  // was, not under a collapsed "handled". Only Done goes there.
  const shown=i=>i.state==='open'||i.state==='later'||i.state==='decided';
  const live=pg.items.filter(shown),rest=pg.items.filter(i=>!shown(i)),main=[];
  const none=t=>kEmpty({icon:'check',title:t,body:pg.items.length?'New things land here when your missions run.':'When a mission runs, what it finds lands here, as things to act on.',
    action:pg.items.length?null:kBtn('Open Missions',()=>openApp('jobs'))});
  if(!live.length)main.push(none(pg.items.length?'Everything is handled':'Nothing yet'));
  else if(document.body.classList.contains('dev-mobile')){
    // a phone shows one item at a time, and its hands
    // the one just decided stays in front, wherever its new state sorts it
    const at=BRIEF.stay?live.findIndex(i=>i.id===BRIEF.stay):-1;if(at>=0)BRIEF.i=at;BRIEF.stay='';
    BRIEF.i=Math.min(BRIEF.i,live.length-1);
    const step=(label,d,off)=>kBtn(label,()=>briefStep(d),{disabled:off,title:d<0?'The one before':'The next one'});
    main.push(briefCard(live[BRIEF.i],true),kBar({},step('Back',-1,BRIEF.i===0),kChip((BRIEF.i+1)+' of '+live.length),step('Next',1,BRIEF.i>=live.length-1)));
  }else pg.groups.forEach(g=>{
    const its=g.items.filter(shown);if(!its.length)return;
    const s=kSec({title:(BRIEF_KIND[g.kind]||[g.label])[0]},its.length>1?kGrid(420,its.map(i=>briefCard(i))):briefCard(its[0]));
    s.dataset.kind=g.kind;main.push(s)});
  if(rest.length)main.push(kFold(rest.length+' handled',{},kGrid(420,rest.map(i=>briefCard(i,true)))));
  const h=new Date().getHours(),greet=(h<5?'Good evening':h<12?'Good morning':h<17?'Good afternoon':'Good evening')
    +(pg.person?', '+pg.person:'');      // by name, as the delivered Brief greets (server._brief_person)
  const c=pg.counts||{};
  const root=kRoot(kPage({},selfTabs('today'),
    kHead({eyebrow:greet+', '+day,title:briefPoint(pg),tint:'var(--acc)',pic:gbPic('mail'),
      sub:pg.open?briefRest(pg):'Everything your missions found is handled.',
      actions:pg.items.length?[kBtn('Play your Brief',()=>briefPlay(),{kind:'primary',title:'As a short story, read aloud'}),
        kBtn('Walk me through it',()=>briefWalk(),{title:agentName()+' talks you through it in a chat'}),
        kBtn('Read it',()=>briefSpeak(),{kind:'quiet',icon:'volume'})]:[]}),
    Object.keys(BRIEF_KIND).filter(k=>c[k]).length>1?kBar({},...Object.keys(BRIEF_KIND).filter(k=>c[k]).map(k=>kBtn(BRIEF_KIND[k][0]+', '+c[k],()=>briefJump(k),{size:'sm'}))):null,
    main,briefSchedLine(pg.schedule)));
  root.dataset.brief='today';
  body.replaceChildren(root);
  selfCount();
}
/* the page opens with the one thing to know: how much of it needs a person */
/* a goal's own steps are counted apart, as they are on Home and in the Goals scene: the number is the same everywhere */
function briefAsks(pg){const on=(pg.items||[]).filter(i=>i.state==='open'&&(i.kind==='needs_you'||i.kind==='decide')),goals=on.filter(i=>i.mission==='your goals').length;return {n:on.length-goals,goals}}
function briefPoint(pg){const {n,goals}=briefAsks(pg);if(!n&&goals)return goals===1?'One thing for your goals.':goals+' things for your goals.';const w=['Nothing','One thing','Two things','Three things','Four things','Five things','Six things','Seven things','Eight things','Nine things'];return (n<w.length?w[n]:n+' things')+(n<2?' needs you.':' need you.')}
function briefRest(pg){const c=pg.counts||{},d=c.done||0,f=c.fyi||0,{n,goals}=briefAsks(pg);return [n&&goals?(goals===1?'One more is':goals+' more are')+' for your goals.':'',d?(d===1?'One is':d+' are')+' done.':'',f?(f===1?'One is':f+' are')+' good to know.':''].filter(Boolean).join(' ')||'Here is what your missions found.'}
/* the stat, and a card in the story, take you to that kind (a phone turns its stack to it) */
function briefJump(k){
  const h=document.querySelector('[data-brief] [data-kind="'+k+'"]');
  if(h)return h.scrollIntoView({behavior:'smooth',block:'start'});
  const at=((BRIEF.page||{}).items||[]).filter(i=>i.state==='open'||i.state==='later'||i.state==='decided').findIndex(i=>i.kind===k);
  if(at>=0){BRIEF.i=at;refreshApp('brief')}
}
function briefWhen(ts){if(!ts)return '';const d=new Date(ts*1000),t=d.toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'});
  const today=new Date();return d.toDateString()===today.toDateString()?t:d.toLocaleDateString(undefined,{weekday:'short'})+' '+t}
/* When the Brief comes: the line at the end of the page, and a sheet to change it. */
function briefSchedLine(s){
  if(!s)return null;
  const on=s.times&&s.times.length;
  if(s.on===false)return kCard({sunk:true},kBar({},kText('Your Brief is switched off'+(on?'. It was set for '+s.times.join(', ')+'.':'.')),kBtn('Turn it on',()=>briefSwitch(true),{size:'sm'})));
  const cos=((BRIEF.page&&BRIEF.page.companies)||[]).filter(c=>!c.on).map(c=>c.name);
  return kCard({sunk:true},kBar({},
    kText(on?`It comes at ${s.times.join(', ')}${s.days==='weekdays'?' on weekdays':' every day'}${s.next_at?'. Next: '+briefWhen(s.next_at):''}${cos.length?'. Without '+cos.join(', '):''}.`:'It isn’t delivered anywhere yet.'),
    kBtn(on?'Change':'Set times',briefSchedEdit,{size:'sm'})));
}
function briefSchedEdit(){
  const s=(BRIEF.page&&BRIEF.page.schedule)||{times:[],days:'daily'};
  const f={times:kInput({value:(s.times||[]).join(', '),placeholder:'08:00, 18:00'}),wk:kCheck('Weekdays only',s.days==='weekdays'),
    ai:kCheck('A short AI summary on top',s.summary==='ai'),tg:kCheck('Send it to Telegram too',s.telegram!==false),cos:briefCompanyTicks()};
  const sh=kSheet({title:'When your Brief comes',sub:'It plays here, and is sent to your phone if one is set up.',
      actions:[kBtn('Turn my Brief off',()=>{sh.close();briefSwitch(false)},{kind:'quiet'}),kBtn('Save',()=>briefSchedSave(f,sh),{kind:'primary'})]},
    kField('Times',f.times,'As many as you like, with commas.'),kStack(f.wk,f.ai,f.tg),
    f.cos.length?kSec({title:'Companies in it',sub:'Their items stay in this app either way.'},kStack(f.cos.map(c=>c.el))):null);
}
/* Which of your companies are in your Brief: one tick each, only when you keep more than one. */
function briefCompanyTicks(){
  const cos=(BRIEF.page&&BRIEF.page.companies)||[];
  return cos.length<2?[]:cos.map(c=>({name:c.name,el:kCheck(c.name,c.on)}));
}
/* This account's Brief on or off. Off keeps the times. */
async function briefSwitch(on){
  try{const r=await fetch('/api/brief/schedule',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({on:!!on})});
    const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);
    toast(on?'Your Brief is on':'Your Brief is off. Nothing is delivered until you turn it on');
    await briefLoad();refreshApp('brief');
  }catch(e){toast('could not save: '+(e.message||e))}
}
async function briefSchedSave(f,sheet){
  const ticked=e=>e.querySelector('input').checked;
  try{const r=await fetch('/api/brief/schedule',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({
      times:f.times.value.split(/[,\s]+/).map(x=>x.trim()).filter(Boolean),days:ticked(f.wk)?'weekdays':'daily',summary:ticked(f.ai)?'ai':'plain',
      telegram:ticked(f.tg),companies:Object.fromEntries(f.cos.map(c=>[c.name,ticked(c.el)]))})});
    const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);
    sheet.close();toast(j.times.length?'The Brief comes at '+j.times.join(', '):'No more scheduled Briefs');
    await briefLoad();refreshApp('brief');
  }catch(e){toast('could not save: '+(e.message||e))}
}
/* ▶ Play: the Brief as a Stage story, built now from what is in it, narrated. */
async function briefPlay(){
  try{const r=await fetch('/api/brief/story',{method:'POST'});const j=await r.json();if(!r.ok)throw new Error(j.error||r.status);
    briefPlayStory(j.cid,j.answer_to)}
  catch(e){toast('could not play the Brief: '+(e.message||e))}
}
async function briefPlayStory(cid,answer_to){
  try{localStorage.setItem('brief.played',String(Date.now()/1000))}catch(e){}
  if(typeof stageOpen!=='function')return;
  await stageOpen(cid,answer_to,0);
  if(typeof stagePlay==='function'&&!STAGE.playing)stagePlay();
}
/* Walk me through it: the agent's own telling, in a chat, with the Stage. One turn, asked for. */
function briefWalk(){
  const pg=BRIEF.page;if(!pg)return;
  const lines=(pg.items||[]).filter(i=>i.state==='open'||i.state==='later').slice(0,20)
    .map(i=>`- [${i.kind}] ${i.title}${i.who?' ('+i.who+')':''}${i.due?' by '+i.due:''}`).join('\n');
  const text=`Walk me through my Brief as a short story on the Stage: what matters most, what to decide, and what to do first. Here it is:\n${lines}`;
  openApp('chat');
  setTimeout(()=>{if(typeof newChat==='function')newChat();
    setTimeout(()=>{if(typeof input!=='undefined'&&input){input.value=text;if(typeof send==='function')send()}},300)},400);
}
/* A Brief that came while you were away: said once, with Play. */
function briefReady(ev){
  toast(`▲ Your ${ev.when||''} Brief: ${ev.headline||''}`,{label:'▶ Play',go:()=>briefPlayStory(ev.cid,ev.answer_to),ms:20000,key:'brief'});
}
async function briefWelcome(){
  const pg=await briefLoad();const ls=pg&&pg.last_story;if(!ls||!pg.open)return;
  let played=0;try{played=+localStorage.getItem('brief.played')||0}catch(e){}
  if(ls.at>played&&Date.now()/1000-ls.at<20*3600){
    try{localStorage.setItem('brief.played',String(ls.at))}catch(e){}
    briefReady({...ls,cid:ls.cid,answer_to:ls.answer_to});
  }
}
function briefStep(d){BRIEF.i=Math.max(0,BRIEF.i+d);refreshApp('brief')}
function briefSpeak(){
  const t=(BRIEF.page&&BRIEF.page.spoken)||'';if(!t)return;
  if(typeof speak==='function'&&typeof VOICE!=='undefined'&&VOICE.tts){speak(t);return}
  try{const u=new SpeechSynthesisUtterance(t);speechSynthesis.cancel();speechSynthesis.speak(u)}catch(e){toast(t.slice(0,160))}
}
async function briefAct(id,action,choice){
  if(BRIEF.busy)return;BRIEF.busy=true;
  const el=document.querySelector(`[data-brief] [data-item="${id}"]`);if(el)el.setAttribute('aria-busy','true');
  try{
    const r=await fetch(`/api/brief/${encodeURIComponent(id)}/act`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action,choice:choice||''})});
    const j=await r.json();
    // the same item filed by other runs goes with it (brief.fold); a decision is answered once
    const it=(BRIEF.page&&BRIEF.page.items||[]).find(x=>x.id===id);
    if(!j.error&&it&&(it.twins||[]).length&&action!=='decide')
      await Promise.all(it.twins.map(t=>fetch(`/api/brief/${encodeURIComponent(t)}/act`,{method:'POST',
        headers:{'Content-Type':'application/json'},body:JSON.stringify({action:action==='decide'?'done':action})}).catch(()=>{})));
    // a mission that stopped waiting closes its question, so the page is read again
    if(j.error){toast(j.error);await briefLoad();refreshApp('brief');return}
    if(action==='decide')BRIEF.stay=id;
    if(action==='decide'&&j.resumed)toast(`→ ${choice}. The mission carries on from where it stopped.`);
    else if(action==='decide'){toast(`→ ${choice}. ${agentName()} is on it, and the reply lands here.`)}
    await briefLoad();refreshApp('brief');if(typeof homeRender==='function')homeRender();
  }catch(e){toast('could not reach the server')}
  finally{BRIEF.busy=false;if(el)el.removeAttribute('aria-busy')}
}
/* Send the draft as you: through /api/tool, which is the gate — mail_send asks
   first (an approval card), and the answer says what happened. */
async function briefSend(id){
  const it=(BRIEF.page&&BRIEF.page.items||[]).find(x=>x.id===id);if(!it||!it.draft)return;
  const to=prompt('Send to (address):',(it.source&&it.source.type==='mail'&&it.who&&/@/.test(it.who))?it.who.match(/[^\s<]+@[^\s>]+/)[0]:'');
  if(!to)return;
  const subject=prompt('Subject:','Re: '+it.title);if(subject==null)return;
  try{
    const j=await (await fetch('/api/tool',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:'mail_send',args:{to,subject,body:it.draft}})})).json();
    toast(j.error||j.output||j.result||'sent');
    if(!j.error)briefAct(id,'done');
  }catch(e){toast('could not reach the server')}
}
async function briefOpenMail(uid){
  try{
    const j=await (await fetch('/api/tool',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:'mail_read',args:{uid:String(uid)}})})).json();
    const text=j.output||j.result||j.error||'';
    if(typeof osAlert==='function')osAlert('Mail',text.slice(0,4000));else alert(text.slice(0,4000));
  }catch(e){toast('could not reach the server')}
}
