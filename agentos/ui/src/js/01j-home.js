/* ================= Home: one place that says what matters now =================
   Under the greeting and the ask box, over whatever scene is on: today's step (27f-goals.js), what
   waits for a yes, what is being worked on, what was finished, the next important thing with its plan,
   and where you left off. One answer from the server (/api/home, home.py), read again when something
   it shows changed. The phone's Home (06c-phone.js) draws the same sections from the same answer.

   A section with nothing in it isn't drawn, so a new machine shows one card and a busy one shows a
   column. Nothing here starts work by itself: every button is the person's.

   On the kit. GUI, SUI and the phone: this. TUI: `bento home` and `bento next`. */
var HOME=HOME||{d:null,at:0,t:0,key:'',tick:0};

async function homeLoad(force){
  if(typeof homeHere==='function'&&!homeHere())return null;
  if(!force&&HOME.d&&Date.now()-HOME.at<15000)return HOME.d;
  HOME.at=Date.now();
  try{const r=await fetch('/api/home');if(!r.ok)return HOME.d;HOME.d=await r.json();
    // on the phone itself, "have this on your phone" is already true
    if(document.body.classList.contains('phone'))HOME.d.next=(HOME.d.next||[]).filter(x=>x.key!=='machine:phone')}catch(e){return HOME.d}
  homeShow();
  clearTimeout(HOME.tick);HOME.tick=0;
  // while something is being made its line moves; nobody looking means nobody asks
  if((HOME.d.working||[]).length)HOME.tick=setTimeout(()=>{HOME.tick=0;if(!document.hidden&&homeSeen())homeLoad(true);else HOME.at=0},4000);
  return HOME.d;
}
function homeHere(){return !(typeof zeroFace==='function'&&zeroFace())}      // a Zero's work is on its hub
/* What a running chat is making, by its name: "Spending tracker · Quick add". The ask bar and the
   small line at the corner said "Read · SPEC.md · step 6 · $0.09", which is the machine's business.
   '' when it isn't making anything with a name. */
function workWords(cid){
  const w=((HOME.d&&HOME.d.working)||[]).find(x=>x.cid===cid||x.id===cid);
  if(!w||!w.title||!(w.total||w.kind==='build'))return'';
  return'Making '+w.title+(w.total?' · '+w.done+' of '+w.total:'');
}
function homeSeen(){return !document.body.classList.contains('has-win')}
/* something Home shows changed: read it again, once for a burst of news */
function homeNews(ms){
  if(typeof gbNews==='function')gbNews(ms);
  if(typeof csdNews==='function')csdNews(ms);if(typeof goalRanAsks==='function')goalRanAsks(ms);if(typeof chatGoalNews==='function')chatGoalNews(ms);       // the right side of Chat (10m-chatside.js)
  if(HOME.t)return;
  HOME.t=setTimeout(()=>{HOME.t=0;homeLoad(true)},ms||500);
}
function homeShow(){
  if(typeof GB!=='undefined'&&GB&&GB.on&&GB.d)gbFoot();
  if(typeof homeRender==='function')homeRender();
  if(document.body.classList.contains('phone')&&typeof phoneHomePaint==='function')phoneHomePaint();
  if(typeof workPaintAll==='function')workPaintAll();
  if(typeof aiBubble==='function')aiBubble();   // Home says what finished: the small line needn't say it again
}

/* ---- the words ---- */
function homeFor(s){s=Math.max(0,Math.round(s));return s<60?'a moment':s<3600?Math.floor(s/60)+' min':Math.floor(s/3600)+' h '+Math.floor(s%3600/60)+' min'}
function homeAgo(t){const s=Date.now()/1000-t;return s<90?'just now':s<3600?Math.floor(s/60)+' min ago':s<86400?Math.floor(s/3600)+' h ago':s<172800?'yesterday':Math.floor(s/86400)+' days ago'}

/* ---- the next thing: one card, wherever it stands ---- */
function nextCard(r,o){
  o=o||{};
  const c=kCard({tint:'var(--acc)',mark:{icon:'zap',tint:'var(--acc)'},title:r.title,sub:r.why});
  if((r.steps||[]).length)c.append(kTodo(r.steps));
  const go=kBtn(r.button||'Start',()=>nextGo(r),{kind:o.quiet?'':'primary'});go.dataset.next='start';
  const later=kBtn('Not now',()=>nextAway(r,'later'),{kind:'quiet'});later.dataset.next='later';
  const never=kBtn('Never',()=>nextAway(r,'never'),{kind:'quiet',title:'Don’t suggest this one again'});never.dataset.next='never';
  c.append(r.key==='machine:brain'?kBar({},go):kBar({},go,later,never));   // the one thing nobody can do without
  return c;
}
async function nextSay(body){
  const r=await fetch('/api/next',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const j=await r.json().catch(()=>({}));if(!r.ok){toast(j.error||'That didn’t work.',{kind:'err'});return null}return j;
}
async function nextAway(r,how){
  if(!await nextSay({key:r.key,do:how}))return;
  if(HOME.d)HOME.d.next=(HOME.d.next||[]).filter(x=>x.key!==r.key);
  toast(how==='never'?'Bento won’t suggest that again.':'Put away for a few days.');
  homeLoad(true);
}
async function nextGo(r){
  const j=await nextSay({key:r.key,do:'start'});if(!j)return;
  if(j.go&&j.go.startsWith('setup:'))return homeSetup(j.go.slice(6));
  if(j.go==='brain-backup'){try{await apiJSON('/api/brain/fallbacks',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({fallbacks:[{executor:j.about.id,model:''}]})});toast('\u2713 Work carries on by itself now. Change it in Settings, Agents.')}catch(e){toast(String(e.message||e),{kind:'err'})}return}
  if(j.go==='project-chat')return projChat(j.about.id);
  if(j.go==='mission-new')return pursuitNew(j.about.say,{company:j.about.name});
  if(j.go==='goal-start')return goalOpen(j.about.id);
  if(j.about.kind==='goal'){goalOpen(j.about.id);const c=await goalApi(goalUrl(j.about.id,'/chat'),'POST',{});return homeSay(c&&c.conversation_id,j.ask)}
  homeSay(j.cid,j.ask);
}
/* a setup step on its own, with the rest of setup out of the way */
function homeSetup(id){if(id==='model')return obBrainAsk();OB.open=id;OB.all=true;openApp('setup');setTimeout(()=>{if(obStep(id)){OB.open=id;obRender()}},700)}
/* the plan, sent as the person's own words in the chat the thing was made in */
async function homeSay(cid,text){
  openApp('chat');
  await new Promise(r=>setTimeout(r,300));
  if(cid&&typeof openConv==='function')await openConv(cid);else newChat();
  const i=document.getElementById('input');if(!i)return;
  i.value=text||'';i.dispatchEvent(new Event('input'));
  if(text)send();
}

/* ---- the sections ---- */
function homeWait(w){
  return {lead:kMark(w.kind==='approval'?'shield':w.kind==='decide'?'k_info':'inbox','var(--warn)','sm'),title:w.title,
    sub:w.kind==='approval'?'Waiting for your yes':w.kind==='decide'?'A decision for you':(w.sub||'From your Brief'),
    on:()=>{if(w.kind==='approval')approvalReveal(w.id);else if(typeof stageOpenRef==='function')stageOpenRef('brief:'+w.id);else openApp('brief')}};
}
function homeWork(w){
  const c=kCard({on:()=>workOpen(w.id),tint:'var(--acc)',mark:{icon:w.kind==='build'?'grid':'sparkles',tint:'var(--acc)'},title:w.title,
    sub:w.now||'Getting started',side:kChip(homeFor(Date.now()/1000-w.started),'acc'),label:'See how '+w.title+' is going'});
  c.dataset.work=w.id;
  if(w.total&&w.done>=w.total)c.append(kText('Every part is made. Giving it a last check.'));      // 100% stood there for four more minutes
  else if(w.total)c.append(kMeter(w.done/w.total,w.done+' of '+w.total+' parts done'));
  else if((w.stages||[]).length&&w.stage>=0)c.append(kText(w.stages.map((s,i)=>i===w.stage?s+' now':i<w.stage?s+' done':s).join(' · ')));
  return c;
}
/* It answered and made nothing: that is an answer to read, never "Ready" with a green tick. "Ready: can you fix
   that for me?" stood on Home after a no, and "Ready: fill the Saturday class" at five of ten. */
function homeAnswer(w){return w.kind!=='build'&&!w.app_id&&!w.total&&!(w.made||[]).length}
function homeDone(w){
  const bad=w.ok===false,answer=!bad&&homeAnswer(w);
  if(answer){
    const c=kCard({mark:{icon:'message',tint:'var(--acc)'},title:w.title,sub:'Answered '+homeAgo(w.ended)});
    const b=kBtn('Read it',()=>{workSeen(w);openApp('chat');setTimeout(()=>openConv(w.cid||w.id),300)},{});b.dataset.home='open';
    c.append(kBar({},b,kBtn('Put away',()=>workSeen(w),{kind:'quiet'})));return c}
  const c=kCard({mark:{icon:bad?'k_alert':'check',tint:bad?'var(--warn)':'var(--ok)'},title:(bad?'Stopped: ':'Ready: ')+w.title,
    sub:bad?(w.why||'It didn’t finish.'):'Finished '+homeAgo(w.ended)});
  const open=kBtn(bad?'See what happened':w.app_id?'Open it':'See it',()=>{workSeen(w);if(!bad&&w.app_id)openApp('ua_'+w.app_id);else workOpen(w.id)},{kind:bad?'':'primary'});
  open.dataset.home='open';
  c.append(kBar({},open,kBtn('Put away',()=>workSeen(w),{kind:'quiet'})));
  return c;
}
async function workSeen(w){
  if(HOME.d)HOME.d.finished=(HOME.d.finished||[]).filter(x=>x!==w&&!(x.id===w.id&&x.ended===w.ended));
  homeShow();
  try{await fetch('/api/work/'+encodeURIComponent(w.id)+'/seen',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({ended:w.ended})})}catch(e){}
}
function homeOpenRecent(r){
  if(r.kind==='app')openApp('ua_'+r.id);
  else if(r.kind==='project'){openApp('projects');projOpen(r.id)}
  else{openApp('chat');setTimeout(()=>openConv(r.id),300)}
}
/* every section, in the order a person needs them; null when there is nothing to say */
function homeBoard(max){
  const d=HOME.d,out=[];if(!d)return null;
  const next=(d.next||[]),has=(d.waiting||[]).length||(d.working||[]).length||(d.finished||[]).length||next.length;
  if((d.waiting||[]).length)out.push(kSec({title:'Waiting for you'},kList(d.waiting.slice(0,3).map(homeWait)),
    d.waiting.length>3||d.waiting_more?kBar({},kBtn('See them all',()=>openApp('brief'),{size:'sm',kind:'quiet'})):null));
  const noGoals=typeof GOALS!=='undefined'&&GOALS&&GOALS.d&&!(GOALS.d.goals||[]).length;
  const goal=(typeof goalHome==='function'&&!(noGoals&&has))?goalHome(1):null;
  if(goal)out.push(kSec({},...goal.childNodes));
  if((d.working||[]).length)out.push(kSec({title:'Working on it now'},...d.working.slice(0,3).map(homeWork)));
  if((d.finished||[]).length)out.push(kSec({title:'Just finished'},...d.finished.slice(0,max||2).map(homeDone)));
  if(next.length)out.push(kSec({title:'Next'},nextCard(next[0]),
    next.length>1?kList(next.slice(1,3).map(r=>({lead:kMark('zap','var(--acc)','sm'),title:r.title,sub:r.why,on:()=>nextSheet(r)}))):null));
  if((d.recent||[]).length)out.push(kSec({title:'Carry on'},kBar({},...d.recent.map(r=>{
    const b=kBtn(r.title.length>30?r.title.slice(0,29)+'…':r.title,()=>homeOpenRecent(r),{size:'sm',icon:r.kind==='app'?'grid':r.kind==='project'?'folder':'message'});b.dataset.home='recent';return b}))));
  return out.length?out:null;
}
function nextSheet(r){
  const sh=kSheet({title:r.title,sub:r.why,actions:[kBtn('Not now',()=>{sh.close();nextAway(r,'later')},{kind:'quiet'}),
    kBtn(r.button||'Start',()=>{sh.close();nextGo(r)},{kind:'primary'})]},(r.steps||[]).length?kTodo(r.steps):null);
}
/* what the column would say, so a repaint only happens when it changed (a minute going by counts) */
function homeBoardKey(){
  if(!HOME.d)return '';
  const {at,...d}=HOME.d;
  return JSON.stringify(d,(k,v)=>k==='lines'?undefined:v)+(d.working||[]).length*Math.floor(Date.now()/60000)
    +(typeof goalHomeKey==='function'?goalHomeKey():'')+((d.finished||[]).length?Math.floor(Date.now()/300000):'');
}
function homeBoardInto(box,max){
  const kids=homeBoard(max);
  box.replaceChildren(...(kids?[kInline(...kids)]:[]));box.hidden=!kids;
  return !!kids;
}
/* earlier files draw Home before this one has run: give it its board once the page has settled */
setTimeout(()=>homeLoad(true),700);
/* the app somebody asked for in setup opens by itself, once: from its first version on, while it's polished */
function homeMade(ev){
  let want='';try{want=sessionStorage.getItem('home.open')||''}catch(e){}
  // an app made in a chat comes with what the answer made, when it ends
  const id=ev.app_id||((ev.made||[]).find(m=>m&&m.kind==='app')||{}).id;
  if(!want||!id)return false;
  try{sessionStorage.removeItem('home.open')}catch(e){}
  setTimeout(()=>loadUserApps().then(()=>{openApp('ua_'+id);
    if(ev.live)toast('Here’s the first version. Bento is still checking and polishing it.',{ms:7000});else if(typeof workSeen==='function')workSeen(ev)}),500);
  return true;
}
/* is Home's column on screen, with something in it? (some scenes hide it, a kiosk has none) */
function homeBoxShown(){
  const g=document.querySelector(document.body.classList.contains('phone')?'#ph-home .ph-goal':'#home .hm-goal');
  if(!g||g.hidden)return false;const r=g.getBoundingClientRect();
  if(r.height<4||r.width<4)return false;
  const win=document.body.classList.contains('has-win');return !win;
}
