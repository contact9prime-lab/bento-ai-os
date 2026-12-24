/* ================= Bento knows itself: Suggested, and How I'm doing =================
   Two tabs in the Brief (the place for "what needs me"), over four server modules:
   selfmodel.py (what it can do here), gaps.py (where it fell short), selfcheck.py (the
   nightly check) and suggest.py (what it proposes).

   Suggested: a card per proposal with why, what a yes would touch, and three answers. A yes
   is this tap and nothing else: no agent can press it, and the server reads the action back
   from its own row, never from this page.
   How I'm doing: what the agent can do on this machine, what isn't working, the answers that
   fell short in the last two weeks, the weekly reading, and the self-check with its switches.

   Faces. GUI and SUI: these tabs. Phone: the same tabs, buttons at --tap. TUI: `bento self`,
   `bento suggest`. Telegram and WhatsApp: not built; a self-check that finds something broken
   is a Brief item, which the delivered Brief already carries.
   `var`, and every repaint finds its box again after an await: a decision broadcasts, and the
   Brief repaints while the request is still in flight. */
var SELFLOOP=(typeof SELFLOOP==='object'&&SELFLOOP)||{n:0,busy:false,told:{}};

function selfTabs(cur){
  const t=kTabs([{id:'today',label:'Today'},{id:'suggested',label:'Suggested',n:SELFLOOP.n||null},{id:'self',label:'How I’m doing'}],cur,selfTab);
  t.dataset.selfTabs=cur;return t;
}
function selfTab(k){if(typeof BRIEF!=='object'||!BRIEF)return;BRIEF.tab=k;refreshApp('brief')}
/* Draw one of the two tabs, unless the person moved on while it was being read. */
function selfShow(body,tab,...kids){
  if(!body||!body.isConnected||BRIEF.tab!==tab)return false;
  const old=body.querySelector('[data-brief]'),top=old&&old.dataset.brief===tab?old.scrollTop:0;
  const root=kRoot(kPage({},selfTabs(tab),kids));root.dataset.brief=tab;
  body.replaceChildren(root);root.scrollTop=top;return true;
}
function selfBody(){const w=winsOf('brief')[0];return w?w.el.querySelector('.wbody'):null}
/* the number on the Suggested tab, kept current without repainting the Brief */
async function selfCount(){
  try{const v=await (await fetch('/api/self/suggestions')).json();selfCountSet((v.open||[]).length)}catch(e){}
}
function selfCountSet(n){
  if(n===SELFLOOP.n)return;SELFLOOP.n=n;
  document.querySelectorAll('[data-self-tabs]').forEach(t=>t.replaceWith(selfTabs(t.dataset.selfTabs)));
}
async function selfApi(path,method,body){
  const r=await fetch(path,{method:method||'GET',headers:body?{'Content-Type':'application/json'}:undefined,body:body?JSON.stringify(body):undefined});
  let j={};try{j=await r.json()}catch(e){}
  if(!r.ok&&!j.error)j.error='Bento didn’t answer ('+r.status+').';
  return j;
}

async function selfRender(body){
  const tab=BRIEF.tab,on=body.querySelector('[data-brief]');
  if(!on||on.dataset.brief!==tab)selfShow(body,tab,kText('Reading…'));
  return tab==='suggested'?sugPaint(body,true):selfPaint(body);
}

/* ---- doors a card or a row opens ---- */
function selfGo(door,recipe){
  door=String(door||'');
  if(door==='app:brief:self'){selfTab('self');return true}
  if(door==='app:brief'){selfTab('today');return true}
  if(door==='app:web'){openApp('web');return true}
  if(door==='app:studio'){openApp('studio');return true}
  if(door==='app:profile'){openApp('profile');return true}
  if(door==='settings:voice'&&typeof placeSettings==='function'){placeSettings('voice')();return true}
  if(door==='app:mission'&&recipe&&typeof JOBS!=='undefined'){JOBS.tab='run';JOBS.pick=recipe;openApp('jobs');refreshApp('jobs');return true}
  if(door.startsWith('mission:')&&typeof pursuitOpen==='function'){pursuitOpen(door.slice(8));return true}
  if(typeof ovGo==='function'&&ovGo(door))return true;
  toast('That place couldn’t be opened from here.',{kind:'warn'});return false;
}
function selfChat(cid,text){
  openApp('chat');
  setTimeout(()=>{
    if(cid&&typeof openConv==='function')openConv(cid);else if(typeof newChat==='function')newChat();
    setTimeout(()=>{const i=document.querySelector('#input');if(i){i.value=text||'';i.focus();i.dispatchEvent(new Event('input',{bubbles:true}))}},450);
  },350);
}

/* ---- Suggested ---- */
function sugCard(r,state){
  const a=r.action||{},open=state==='open',sp=r.soul;
  const does=(label,choice,o)=>{const b=kBtn(label,()=>sugAct(r.key,choice),{size:'sm',...o});b.dataset.choice=choice;return b};
  /* one line of the soul: what is there now and what it would say, and the reason when the
     soul has changed since and the line can no longer be made as proposed */
  const soul=a.type==='soul'&&sp?kCard({sunk:true},sp.before?kText('Now: “'+sp.before+'”'):null,kText((sp.before?'After: “':'New line: “')+sp.after+'”',true),
    sp.problem&&open?kNote('This can’t be made as proposed: '+sp.problem+'.','warn'):null):null;
  if(soul)soul.dataset.soul='1';
  const hands=open?[does(r.button||'Yes','approve',{kind:'primary'}),does('Not now','later'),does('Never','never',{kind:'quiet',title:'Don’t suggest this again'})]
    :[kChip(state==='later'?'Sleeping':state==='approved'?'You said yes':'You said never',state==='approved'?'ok':''),
      r.can_undo?does('Undo','undo',{title:'Put the soul back as it was before this line'})
        :a.type==='soul'&&state==='approved'?null:does(state==='approved'?'Show again':'Bring it back','reopen')];
  const c=kCard({title:r.title,sub:r.kind_words||'',side:r.from_model?kChip('From the AI','acc'):null},
    kLines(['Why: '+(r.why||''),'A yes would: '+(r.touches||'')]),
    a.type==='schedule'?kNote('“'+(a.prompt||'')+'” every day at '+(a.at||'')):null,soul,
    (r.grants||[]).length&&typeof jobGrantWords==='function'?kFold('What it would be allowed',{open:true},kLines(r.grants.map(jobGrantWords))):null,
    a.type==='skill'?kFold('The skill, in full',{},kCode(a.text||'')):null,kBar({},hands));
  c.dataset.key=r.key;c.dataset.state=state;return c;
}
async function sugPaint(body,look){
  const v=await selfApi('/api/self/suggestions'+(look?'?look=1':''));
  if(v.error)return selfShow(body,'suggested',kNote(v.error,'err'));
  const s=v.settings||{},cards=(l,st)=>kGrid(420,l.map(r=>sugCard(r,st||r.state)));
  selfCountSet((v.open||[]).length);
  const on=kCheck('Suggest things to me',s.on,async x=>{const j=await selfApi('/api/self/settings','PUT',{suggest:{on:x}});
    if(j.error)toast(j.error,{kind:'err'});else toast(x?'I’ll suggest things again.':'I won’t suggest anything new.');
    sugPaint(selfBody())});
  selfShow(body,'suggested',
    kHead({title:'Things I think you’d want',sub:'Nothing here happens until you say yes.',actions:[on]}),
    (v.open||[]).length?cards(v.open,'open'):kEmpty({icon:'sparkles',title:s.on?'Nothing to suggest right now':'Suggestions are off',
      body:s.on?'I notice things from what this machine already knows, at most '+(s.per_day||3)+' new ones a day.':'Switch them on above and I’ll put what I notice here.'}),
    (v.quiet||[]).map(q=>kBar({},kText('Not suggesting '+q.words+' any more, because you said never twice.'),kBtn('Suggest these again',()=>sugAgain(q.kind),{size:'sm'}))),
    (v.later||[]).length?kFold(v.later.length+' sleeping',{},cards(v.later,'later')):null,
    (v.decided||[]).length?kFold(v.decided.length+' answered',{},cards(v.decided)):null);
}
async function sugAct(key,choice){
  if(SELFLOOP.busy)return;SELFLOOP.busy=true;
  const el=document.querySelector(`[data-brief] [data-key="${CSS.escape(key)}"]`);if(el)el.setAttribute('aria-busy','true');
  try{
    const j=await selfApi('/api/self/suggestions/'+encodeURIComponent(key)+'/act','POST',{choice});
    if(j.error){toast(j.error,{kind:'err'});return}
    const a=j.action;
    if(choice==='approve'&&a){
      if(a.type==='open')selfGo(a.door,a.recipe);
      else if(a.type==='chat')selfChat(a.conversation_id,a.text);
      else if(j.done)toast(j.done);
    }else if(choice==='undo')toast(j.done||'The soul is back as it was.');
    else if(choice==='never')toast('I won’t suggest that again.');
    else if(choice==='later')toast('I’ll bring it back in a week if it still holds.');
  }finally{
    SELFLOOP.busy=false;
    if(selfBody()&&BRIEF.tab==='suggested')sugPaint(selfBody());else selfCount();
  }
}
async function sugAgain(kind){
  const j=await selfApi('/api/self/suggestions/again','POST',{kind});
  if(j.error){toast(j.error,{kind:'err'});return}
  if(selfBody())sugPaint(selfBody(),true);
}

/* ---- How I'm doing ---- */
var SELF_STATE={ready:['Working','ok'],needs:['Needs a step','warn'],off:['Not set up',''],unknown:['Not checked',''],ok:['Passed','ok'],warn:['Look at it','warn'],bad:['Not working','err'],skip:['Not checked','']};
function selfRow(r,door){
  const st=SELF_STATE[r.state]||[r.state,''];
  return kRow({title:r.name,sub:r.line||'',meta:[kChip(st[0],st[1]),
    door&&r.place?kBtn(r.state==='ready'||r.state==='ok'?'Open':r.state==='off'?'Set it up':'Fix it',()=>selfGo(r.place),{size:'sm'}):null].filter(Boolean)});
}
function selfCap(t){t=String(t||'');return t.charAt(0).toUpperCase()+t.slice(1)}
function selfGap(g,words){
  const at=new Date(g.at*1000),when=at.toLocaleDateString(undefined,{day:'numeric',month:'short'})+' '+at.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
  const c=kCard({sunk:!!g.dismissed,title:selfCap((words||{})[g.kind]||g.kind),sub:when+(g.brain?' · '+g.brain:'')},
    kLines([g.asked?'You asked: '+g.asked:'','What happened: '+(g.happened||'')].filter(Boolean)),
    kBar({},kBtn('Open the chat',()=>{openApp('chat');setTimeout(()=>openConv(g.conversation_id),500)},{size:'sm'}),
      kBtn(g.dismissed?'Count it again':'Not a problem',()=>selfGapDismiss(g.id,!g.dismissed),{size:'sm',kind:'quiet'})));
  c.dataset.gap=g.kind;return c;
}
async function selfPaint(body){
  const [me,gp]=await Promise.all([selfApi('/api/self'),selfApi('/api/self/gaps')]);
  if(me.error)return selfShow(body,'self',kNote(me.error,'err'));
  const lt=me.lately||{},ck=me.check,s=me.settings||{},sum=gp.summary||lt,gaps=gp.gaps||[],rv=gp.review||me.review;
  const bad=(me.not_working||[]).filter(r=>r.state==='bad'),look=(me.not_working||[]).filter(r=>r.state!=='bad'),count=gaps.filter(g=>!g.dismissed).length;
  const again=()=>{if(selfBody()&&BRIEF.tab==='self')selfPaint(selfBody())};
  const save=async patch=>{const j=await selfApi('/api/self/settings','PUT',{selfcheck:patch});
    if(j.error){toast(j.error,{kind:'err'});again()}else toast('Saved.')};
  const check=kBtn(me.running?'Checking…':'Check now',async()=>{check.disabled=true;check.textContent='Checking…';
    const j=await selfApi('/api/self/check','POST');
    if(j.error)toast(j.error,{kind:'err'});else toast(j.words||'Checked.',{kind:j.bad?'warn':'ok'});again()},{kind:'primary',disabled:me.running});
  const read=kBtn('Read them now',async()=>{read.disabled=true;read.textContent='Reading…';
    const j=await selfApi('/api/self/review','POST');
    if(j.error)toast(j.error,{kind:'err'});else if(j.why)toast(j.why,{kind:'warn'});again();selfCount()},
    {size:'sm',disabled:!count,title:'One AI call. It can only propose something, and each waits for your yes.'});
  const at=kInput({value:s.at||'03:30',label:'Time of the nightly self-check'});at.onchange=()=>save({at:at.value.trim()});
  const list=l=>kGrid(420,l.map(g=>selfGap(g,gp.words)));
  const said=rv&&rv.reading?kCard({tint:'var(--acc)',title:'The weekly reading',sub:new Date(rv.at*1000).toLocaleDateString()+(rv.by?' · read by '+rv.by:'')+(rv.proposals?' · '+rv.proposals+(rv.proposals===1?' proposal':' proposals')+' on Suggested':'')+' · the AI’s reading, not a measurement'},kWords(rv.reading,true)):null;
  if(said)said.dataset.reading='1';
  selfShow(body,'self',
    kHead({title:'How I’m doing',sub:ck?ck.words:'I check myself once a night and file what isn’t working here in your Brief.',actions:[check]}),
    kGrid(170,kStat(String(sum.turns||0),'answers in '+(sum.days||14)+' days'),kStat(String(sum.short||0),'fell short'+(sum.turns?' ('+(sum.rate||0)+'%)':'')),
      kStat(ck?(ck.bad?String(ck.bad):'All good'):'–',ck?(ck.bad?'not working at the last self-check':'at the last self-check'):'no self-check yet')),
    bad.length?kSec({title:'Not working right now'},kList(bad.map(r=>selfRow(r,true)))):null,
    look.length?kSec({title:'Worth a look'},kList(look.map(r=>selfRow(r,true)))):null,
    kSec({title:'What I can do here',sub:me.live?'':'Bento’s server isn’t answering, so channels and tool servers weren’t checked.'},kList((me.can||[]).map(r=>selfRow(r,true)))),
    kSec({title:'Where I fell short',sub:(sum.words||'')+((sum.from_words||[]).length?' Corrections, repeats and “I can’t” are read from the words used, so a few may be miscounted.':''),actions:[read]},
      said?said:rv&&rv.why?kNote(rv.why):null,
      gaps.length?list(gaps.slice(0,6)):null,gaps.length>6?kFold((gaps.length-6)+' more',{},list(gaps.slice(6,60))):null),
    kSec({title:'Self-check'},kCard({},
      kCheck('Every night',s.on,x=>save({on:x})),kField('At',at),
      kCheck('Ask the AI too',s.model,x=>save({model:x})),me.cost?kText(me.cost):null,
      kCheck('Read what fell short once a week',s.review,x=>save({review:x}))),
      ck?kFold('What the last one checked',{},kList((ck.results||[]).map(r=>selfRow(r,r.state==='bad'||r.state==='warn')))):null));
}
async function selfGapDismiss(id,on){
  const j=await selfApi('/api/self/gaps/'+encodeURIComponent(id)+'/dismiss','POST',{on:!!on});
  if(j.error){toast(j.error,{kind:'err'});return}
  if(selfBody()&&BRIEF.tab==='self')selfPaint(selfBody());
}

/* the server's news: a new suggestion is said once, a finished self-check repaints */
function selfPulse(ev){
  const box=typeof winsOf==='function'?selfBody():null;
  if(ev.suggested&&ev.suggested.length){
    const fresh=ev.suggested.filter(s=>!SELFLOOP.told[s.key]);
    fresh.forEach(s=>SELFLOOP.told[s.key]=1);
    if(fresh.length)toast(fresh.length===1?'A suggestion: '+String(fresh[0].title||'').slice(0,80):fresh.length+' suggestions are waiting in your Brief',
      {label:'Look',go:()=>{if(typeof BRIEF==='object'&&BRIEF)BRIEF.tab='suggested';openApp('brief');refreshApp('brief')},ms:9000});
    selfCount();
    if(box&&BRIEF.tab==='suggested')sugPaint(box);
  }
  if((ev.check||ev.review)&&box&&BRIEF.tab==='self'&&!box.querySelector(':focus'))selfPaint(box);
  if(ev.review)selfCount();
}
