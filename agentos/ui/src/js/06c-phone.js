/* ================= the phone layout =================
   On a phone Bento used to be the desktop made narrow: a menu bar, a dock of eight
   40px icons, the 3D town behind a floating prompt bar, and windows as sheets with a
   red ✕. Asked for as "this experience of using bento on the mobile is amazing …
   apps should be having apps space, it becomes a safe space for agents and apps".

   So a phone gets what a phone has. A tab bar (Home, Apps, Chat, Brief, More) stands
   where the dock and the menu bar were. Home says what waits for you and what is
   running. Apps is the app space: every app as an icon, and a sheet per app that says
   what it may reach. An open app fills the screen with a back arrow, and the phone's
   own back (Android's button, the edge swipe of an installed web app) steps out of it.

   It is a filter over the same page, never a second one (the Zero face's rule): every
   app, window and event is the desktop's. `body.phone` is decided in 00a-device.js so
   the first paint is already this, and 48-phone.css is every rule.

   Rules that will bite:
   - Back MINIMISES, it doesn't close. An app left with back keeps its place; "Open now"
     is where one is closed. Closing on back lost a half-typed message.
   - Back is ONE history entry, kept while there is anything to step back from
     (phoneGuard). Never push per step and rewind with history.go: see "back" below.
   - Nothing here decides a permission. The app sheet reads the app's own grants
     (`/api/apps/{id}/manifest`) and says them with the Permissions app's sentence. */
var PHONE={tab:'home',guard:false,pending:false,q:'',sheet:'',top:'',newsT:0,tick:0,press:0};
var PHONE_TABS=[['home','Home','home'],['apps','Apps','grid'],['chat','Chat','channels'],
                ['brief','Brief','inbox'],['more','More','more']];

function phoneEl(id){return document.getElementById(id)}
/* This file loads after the ones that call into it (the home line, the socket), and a `var`
   is undefined until its line has run: one early call threw at the top level and stopped
   the whole bundle. Every door in asks this first. */
function phoneReady(){return typeof PHONE==='object'&&!!PHONE&&typeof PHONE_TABS==='object'&&!!PHONE_TABS&&phoneOn()}
function phoneVisibleWins(){
  const out=[];
  if(typeof WM==='undefined')return out;
  WM.wins.forEach(w=>{if(!w.min&&(typeof deskVisible!=='function'||deskVisible(w)))out.push(w)});
  return out.sort((a,b)=>(+b.el.style.zIndex||0)-(+a.el.style.zIndex||0));
}
function phoneTop(){return phoneVisibleWins()[0]||null}
function phoneOpenWins(){
  const out=[];
  if(typeof WM!=='undefined')WM.wins.forEach(w=>out.push(w));
  return out;
}

/* ---- on and off ---- */
function phoneApply(){
  if(typeof PHONE!=='object'||!PHONE)return;
  const on=phoneOn(), root=phoneEl('phone'), tabs=phoneEl('ptabs');
  if(!root||!tabs)return;
  root.hidden=!on;tabs.hidden=!on;
  // on the desktop layout, the power menu carries the way back
  const pm=phoneEl('pm-phone');if(pm)pm.hidden=on||!(typeof isMobile==='function'&&isMobile())||document.body.classList.contains('kiosk');
  if(!on){
    phoneSheetClose();
    clearInterval(PHONE.tick);PHONE.tick=0;
    document.body.classList.remove('ph-t-home','ph-t-apps','ph-t-more','ph-kb');
    return;
  }
  // a reload keeps the browser's history: if we are standing on our own entry, say so
  try{PHONE.guard=!!(history.state&&history.state.ph)}catch(e){PHONE.guard=false}
  phoneTabsBuild();
  phoneShow(PHONE.tab,true);
  phoneSync();
  if(!PHONE.tick)PHONE.tick=setInterval(()=>{if(!document.hidden&&phoneOn())phoneNews(true)},30000);
  phoneNews(true);
}
function phoneLayout(on){
  try{localStorage.setItem('phone.shell',on?'1':'0')}catch(e){}
  if(typeof applyDevice==='function')applyDevice();
  phoneApply();
  ['buildDock','buildDeck','buildDesktop','applyImmersive'].forEach(f=>{try{if(typeof window[f]==='function')window[f]()}catch(e){}});
  if(typeof fitWindowsToDevice==='function')fitWindowsToDevice();
}

/* ---- the tab bar ---- */
function phoneTabsBuild(){
  const tabs=phoneEl('ptabs');if(!tabs)return;
  const ok=id=>typeof zeroAllows!=='function'||zeroAllows(id);
  const list=PHONE_TABS.filter(t=>t[0]==='home'||t[0]==='apps'||t[0]==='more'||ok(t[0]));
  tabs.style.setProperty('--n',list.length);
  tabs.innerHTML=list.map(t=>`<button type="button" data-t="${t[0]}" aria-label="${t[1]}">`
    +`<span class="pt-ic">${uiIcon(t[2],24)}<i class="pt-badge" hidden></i></span><span class="pt-l">${t[1]}</span></button>`).join('');
  tabs.querySelectorAll('button').forEach(b=>b.onclick=()=>phoneTab(b.dataset.t));
}
function phoneTab(t){
  if(typeof AIB!=='undefined'&&AIB.seen)setTimeout(aiBubble,350);
  if(t==='chat'||t==='brief'){
    phoneSheetClose();
    openApp(t);
    return;
  }
  // a pane: everything open steps back, and stays open (Open now brings it back)
  phoneSheetClose();
  phoneVisibleWins().forEach(w=>minimizeWin(w,true));
  phoneShow(t);
  phoneGuard();
}
function phoneShow(t,quiet){
  if(['home','apps','more'].indexOf(t)<0)t='home';
  PHONE.tab=t;
  ['home','apps','more'].forEach(x=>{const el=phoneEl('ph-'+x);if(el)el.hidden=x!==t;
    document.body.classList.toggle('ph-t-'+x,x===t)});
  if(t==='home')phoneHomePaint();
  else if(t==='apps')phoneAppsPaint();
  else phoneMorePaint();
  if(!quiet){const el=phoneEl('ph-'+t);if(el)el.scrollTop=0}
  phoneTabsMark();
}
function phoneTabsMark(){
  const tabs=phoneEl('ptabs');if(!tabs)return;
  const top=phoneTop();
  const cur=top?(top.app.id==='chat'?'chat':top.app.id==='brief'?'brief':'apps'):PHONE.tab;
  tabs.querySelectorAll('button').forEach(b=>{const on=b.dataset.t===cur;
    b.classList.toggle('on',on);if(on)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current')});
}

/* ---- back ----
   ONE history entry (the guard) is kept while there is something to step back from, so the
   phone's own back (Android's button, an installed app's edge swipe) lands here first.
   Pressed, it undoes whatever is on top, and the guard is armed again if anything is left.
   With nothing left it is dropped, so the next back leaves Bento as a phone expects.

   The first cut pushed an entry per step and rewound with history.go(-n). A push right
   after a go is committed in the other order, the count drifted, and the next rewind
   went past our own entries and unloaded the page. So: never more than one entry, and
   while a back of ours is in flight (`pending`) nothing is pushed until it has landed. */
function phoneUndoable(){
  if(PHONE.sheet||phoneTop()||PHONE.tab!=='home')return true;
  return ['#notifpanel','#powermenu','#startmenu','#ccpop'].some(s=>{const el=document.querySelector(s);return el&&el.classList.contains('show')});
}
function phoneGuard(){
  if(!phoneReady()||PHONE.pending)return;
  const need=phoneUndoable();
  if(need&&!PHONE.guard){
    try{history.pushState({ph:1},'')}catch(e){return}
    PHONE.guard=true;
  }else if(!need&&PHONE.guard){
    PHONE.guard=false;PHONE.pending=true;
    try{history.back()}catch(e){PHONE.pending=false}
  }
}
function phoneBack(){phoneBackStep();phoneGuard()}
/* A tap beside something that is open over the page puts it away, and does nothing else. It used to press
   whatever was underneath: beside the list of chats that was "Open in Missions". */
var OVERTAP=0;
addEventListener('pointerdown',e=>{
  const t=e.target;if(!t||!t.closest||t.closest('#pops,.ap-float,.dlg-scrim'))return;
  const d=document.querySelector('.win.active .chatwrap.drawer')||document.querySelector('.chatwrap.drawer');
  if(d&&!t.closest('.cside')){d.classList.remove('drawer');OVERTAP=Date.now();return}
  if(!phoneOn())return;
  for(const s of ['#notifpanel','#powermenu','#ccpop','#ctxmenu']){
    const el=document.querySelector(s);
    if(el&&el.classList.contains('show')&&!el.contains(t)){popClose(el);OVERTAP=Date.now();return}
  }
},true);
addEventListener('click',e=>{if(OVERTAP&&Date.now()-OVERTAP<900){OVERTAP=0;e.preventDefault();e.stopImmediatePropagation()}},true);
/* One step back: whatever is on top. Returns whether anything was undone. */
function phoneBackStep(){
  if(PHONE.sheet){phoneSheetClose();return true}
  for(const s of ['#notifpanel','#powermenu','#startmenu','#ccpop','#ctxmenu']){
    const el=document.querySelector(s);
    if(el&&el.classList.contains('show')){if(typeof popClose==='function')popClose(el);else el.classList.remove('show');return true}
  }
  const top=phoneTop();
  if(top){
    const body=top.el;
    const back=body.querySelector('.two-pane.detail .tp-back');
    if(back){back.click();return true}
    const drawer=body.querySelector('.chatwrap.drawer');
    if(drawer){drawer.classList.remove('drawer');return true}
    minimizeWin(top);
    return true;
  }
  if(PHONE.tab!=='home'){phoneShow('home');return true}
  return false;
}
addEventListener('popstate',()=>{
  if(!phoneReady())return;
  if(PHONE.pending){PHONE.pending=false;phoneGuard();return}   // our own back has landed
  PHONE.guard=false;
  phoneBackStep();
  phoneGuard();
});
/* The title bar's ✕ is the back arrow here (48-phone.css draws it). Caught before the
   window's own handler, which closes. */
document.addEventListener('click',e=>{
  if(!phoneOn())return;
  const b=e.target.closest&&e.target.closest('.win .tbtns .cls');
  if(!b)return;
  e.preventDefault();e.stopPropagation();
  phoneBack();
},true);

/* ---- what the window manager tells us ---- */
function phoneSync(){
  if(!phoneReady())return;
  const top=phoneTop();
  PHONE.top=top?top.key:'';
  phoneGuard();                                  // an app in front is something to step back from
  if(top)phoneWinDress(top);
  phoneTabsMark();
  if(!top){
    if(PHONE.tab==='home')phoneHomePaint();
    else if(PHONE.tab==='apps')phoneAppsPaint();
  }
}
/* An app you made says what it may reach, from its own title bar. */
function phoneWinDress(w){
  if(w._phDressed||!String(w.app.id).startsWith('ua_'))return;
  const right=w.el.querySelector('.ttl .tright');if(!right)return;
  w._phDressed=true;
  const b=document.createElement('button');
  b.className='ph-shield';b.type='button';b.title='What this app may reach';
  b.setAttribute('aria-label','What this app may reach');
  b.innerHTML=uiIcon('shield',20);
  b.onclick=e=>{e.stopPropagation();phoneAppSheet(w.app.id)};
  right.appendChild(b);
}

/* ---- Home ---- */
function phoneGreeting(){
  const hr=new Date().getHours();
  const part=dayHello(hr);
  const me=(typeof USERS!=='undefined'&&USERS.me&&USERS.me.multiuser)?String(USERS.me.display||USERS.me.name||'').trim().split(/\s+/)[0]:'';
  return part+(me?', '+me:'');
}
function phoneWaiting(){
  const ap=(typeof APPROVALS!=='undefined')?Object.keys(APPROVALS).length:0;
  const c=(typeof BRIEF!=='undefined'&&BRIEF&&BRIEF.page&&BRIEF.page.counts)||{};
  // what a goal asks has its own card on Home, so Home's count leaves it out; the Brief's badge doesn't
  const g=k=>((BRIEF&&BRIEF.page&&BRIEF.page.items)||[]).filter(i=>i.kind===k&&i.state==='open'&&(i.source||{}).type==='goal').length;
  const needs=+c.needs_you||0,decide=+c.decide||0,mine=(typeof BRIEF!=='undefined'&&BRIEF);
  return {approvals:ap,needs:mine?Math.max(0,needs-g('needs_you')):needs,decide:mine?Math.max(0,decide-g('decide')):decide,brief:needs+decide};
}
function phoneWorkWords(){
  const n=(typeof RUNNING!=='undefined')?RUNNING.size:0;
  const build=(typeof BUILD_LIVE!=='undefined')&&BUILD_LIVE;
  return [n?`${n} ${n===1?'chat':'chats'}`:'',build?'an app in App Studio':''].filter(Boolean).join(' and ');
}
function phoneOpenStrip(){
  const wins=phoneOpenWins();
  if(!wins.length)return '';
  return `<div class="ph-sec">Open now</div><div class="ph-open">`
    +wins.map(w=>`<span class="ph-openi" data-k="${esc(w.key)}"><button type="button" class="ph-openb" data-k="${esc(w.key)}">`
      +`${appIcon(w.app.id,36)}<span>${esc(w.app.title)}</span></button>`
      +`<button type="button" class="ph-openx" data-x="${esc(w.key)}" aria-label="Close ${esc(w.app.title)}">${uiIcon('x',16)}</button></span>`).join('')
    +`</div>`;
}
function phoneOpenWire(box){
  box.querySelectorAll('.ph-openb').forEach(b=>b.onclick=()=>{const w=WM.wins.get(b.dataset.k);if(!w)return;
    if(w.min)restoreWin(w);focusWin(w)});
  box.querySelectorAll('.ph-openx').forEach(b=>b.onclick=()=>{const w=WM.wins.get(b.dataset.x);if(w)closeWin(w);phoneSync();
    if(PHONE.tab==='home')phoneHomePaint();else if(PHONE.tab==='apps')phoneAppsPaint()});
}
function phoneRecentApps(n){
  const ids=(typeof launcherIds==='function')?launcherIds():[];
  let used=[];try{used=JSON.parse(localStorage.getItem('phone.recent')||'[]')}catch(e){}
  const mine=ids.filter(id=>id.startsWith('ua_'));
  const seen=new Set(), out=[];
  [...used,...mine,'chat','goals','jobs','files','store','studio','settings','browser'].forEach(id=>{
    if(out.length>=n||seen.has(id)||!APPS[id]||ids.indexOf(id)<0)return;seen.add(id);out.push(id)});
  return out;
}
function phoneUsed(id){
  if(!id||id==='chat'||id==='brief')return;
  let used=[];try{used=JSON.parse(localStorage.getItem('phone.recent')||'[]')}catch(e){}
  used=[id,...used.filter(x=>x!==id)].slice(0,12);
  try{localStorage.setItem('phone.recent',JSON.stringify(used))}catch(e){}
}
function phoneTile(id,px){
  const a=APPS[id];if(!a)return '';
  return `<button type="button" class="ph-app" data-app="${esc(id)}">${appIcon(id,px||56)}<span>${esc(a.title)}</span></button>`;
}
function phoneTilesWire(box){
  box.querySelectorAll('.ph-app[data-app]').forEach(b=>{
    const id=b.dataset.app;
    let held=false;
    const start=()=>{held=false;clearTimeout(PHONE.press);PHONE.press=setTimeout(()=>{held=true;phoneAppSheet(id)},480)};
    const stop=()=>clearTimeout(PHONE.press);
    b.addEventListener('touchstart',start,{passive:true});
    b.addEventListener('touchend',stop);b.addEventListener('touchmove',stop,{passive:true});b.addEventListener('touchcancel',stop);
    b.oncontextmenu=e=>{e.preventDefault();stop();phoneAppSheet(id)};
    b.onclick=e=>{if(held){e.preventDefault();held=false;return}phoneUsed(id);openApp(id)};
  });
}
function phoneHomePaint(){
  if(!phoneReady())return;
  const box=phoneEl('ph-home');if(!box||box.hidden)return;
  const who=(typeof agentName==='function')?agentName():'Bento';
  const brain=(typeof immersiveBrainText==='function')?immersiveBrainText():'';
  const work=phoneWorkWords(), wt=phoneWaiting();
  let date='';try{date=new Date().toLocaleDateString(undefined,{weekday:'long',day:'numeric',month:'long'})}catch(e){}
  const dot=document.getElementById('statdot');
  const online=!dot||dot.classList.contains('on');
  const unread=(typeof NOTIF!=='undefined'&&NOTIF.unread)||0;
  // the same Home as the desktop's (01j-home.js): today's step, what waits, what's being made, what's next
  const board=(typeof HOME!=='undefined'&&HOME&&HOME.d)?homeBoardKey():'';
  const cards=[];
  if(board)cards.length=0;
  else if(wt.approvals)cards.push(`<button type="button" class="ph-card warn" data-go="approval"><b>${wt.approvals}</b>`
    +`<span>${wt.approvals===1?'step is':'steps are'} waiting for your yes</span></button>`);
  if(!board&&wt.needs)cards.push(`<button type="button" class="ph-card" data-go="brief"><b>${wt.needs}</b><span>${wt.needs===1?'thing needs':'things need'} you</span></button>`);
  if(!board&&wt.decide)cards.push(`<button type="button" class="ph-card" data-go="brief"><b>${wt.decide}</b><span>${wt.decide===1?'decision':'decisions'} to make</span></button>`);
  const three=(typeof homeOpeners==='function')?homeOpeners(3):[];
  // what a goal's own card already shows isn't counted a second time under Waiting
  const goal=board||((typeof goalHomeKey==='function')?goalHomeKey():'');
  const recent=phoneRecentApps(8);
  const html=`<header class="ph-top">
      <div class="ph-hi"><h1>${esc(phoneGreeting())}</h1><span>${esc(date)}</span></div>
      <button type="button" class="ph-bell" aria-label="Notifications">${typeof svgBell==='function'?svgBell(20):''}${unread?`<i>${unread>99?'99+':unread}</i>`:''}</button>
    </header>
    <button type="button" class="ph-agent${work?' busy':''}" data-go="${work?'office':'chat'}">
      ${typeof avatarImg==='function'?avatarImg('@agent','ph-face'):''}
      <span class="ph-agent-t"><b>${esc(who)}</b><span>${esc(work?('Working on '+work):online?(brain?'Ready · '+brain:'Ready'):'Trying to reach your Bento…')}</span></span>
      <i class="ph-dot${online?' ok':''}" aria-hidden="true"></i>
    </button>
    <div class="ph-goal"></div>
    ${board&&(HOME.d.working||[]).length+(HOME.d.waiting||[]).length?'':phoneInstallCard()}
    ${board?(HOME.d.waiting||[]).length?'':`<div class="ph-calm">${uiIcon('check',16)}<span>Nothing is waiting for you.</span></div>`:cards.length?`<div class="ph-sec">Waiting for you</div><div class="ph-cards">${cards.join('')}</div>`
      :`<div class="ph-calm">${uiIcon('check',16)}<span>Nothing is waiting for you.</span></div>`}
    ${phoneOpenStrip()}
    <div class="ph-sec">${recent.some(id=>id.startsWith('ua_'))?'Your apps':'Apps'}<button type="button" class="ph-all" data-go="apps">All apps</button></div>
    <div class="ph-grid">${recent.map(id=>phoneTile(id,52)).join('')}</div>
    ${three.length&&!(board&&(HOME.d.next||[]).length)?`<div class="ph-sec">Try asking</div><div class="ph-chips">${three.map((c,i)=>`<button type="button" class="ph-chip" data-c="${i}">${esc(c)}</button>`).join('')}</div>`:''}`;
  if(typeof goalsList==='function'&&(!GOALS||!GOALS.d))goalsList().then(d=>{if(d)phoneHomePaint()});
  if(box.dataset.h===html+goal)return;
  const at=document.activeElement;if(at&&box.contains(at)&&/^(INPUT|TEXTAREA)$/.test(at.tagName))return;   // somebody is answering a question
  box.dataset.h=html+goal;box.innerHTML=html;
  const gb=box.querySelector('.ph-goal'),ge=(!board&&typeof goalHome==='function')?goalHome(2):null;
  if(board)homeBoardInto(gb,3);else if(ge)gb.append(ge);else gb.remove();
  if(gb.isConnected&&typeof gbPhone==='function'){gb.hidden=false;gb.prepend(gbPhone());gbPhonePaint()}   // your goals as a box, over the cards
  phoneTilesWire(box);phoneOpenWire(box);phoneInstallWire(box);
  box.querySelector('.ph-bell').onclick=async()=>{if(typeof openNotifPanel==='function'){await openNotifPanel();phoneGuard()}};
  box.querySelectorAll('[data-go]').forEach(b=>b.onclick=()=>{
    const g=b.dataset.go;
    if(g==='apps')phoneTab('apps');
    else if(g==='approval'){const id=Object.keys(APPROVALS)[0];if(id&&typeof approvalReveal==='function')approvalReveal(id)}
    else openApp(g);
  });
  box.querySelectorAll('.ph-chip').forEach(b=>b.onclick=()=>{
    const inp=document.getElementById('omni-in');if(!inp)return;
    inp.value=three[+b.dataset.c]||'';inp.dispatchEvent(new Event('input'));inp.focus();
  });
}

/* ---- the app space ---- */
var PHONE_PC=new Set(['terminal','logs','tokens','train','control','syssettings','apps','hostscreen','remotedesk','taskmgr','mission','evals','snapshots','arena','shortcuts','setup','about','browser']);
function phoneGroups(){
  const ids=(typeof launcherIds==='function')?launcherIds():[];
  const have=new Set(ids), used=new Set(), out=[];
  const mine=ids.filter(id=>id.startsWith('ua_'));
  if(mine.length){out.push({name:'Your apps',apps:mine,mine:true});mine.forEach(id=>used.add(id))}
  // what runs or shows on the computer's own screen, and the tools for looking under the bonnet: they stay one
  // tap away, but a list where Vim stands beside Chat isn't one somebody reads on a phone
  const pc=ids.filter(id=>PHONE_PC.has(id)||!APPS[id]||APPS[id].native);pc.forEach(id=>used.add(id));
  const groups=(typeof DECK!=='undefined'&&DECK&&DECK.groups)||[];
  groups.forEach(g=>{
    const apps=(g.apps||[]).filter(id=>have.has(id)&&!used.has(id)&&APPS[id]);
    if(!apps.length)return;apps.forEach(id=>used.add(id));
    out.push({name:g.name||'Apps',apps});
  });
  const rest=ids.filter(id=>!used.has(id)&&APPS[id]);
  if(rest.length)out.push({name:out.length?'More':'Apps',apps:rest});
  const on=pc.filter(id=>APPS[id]);
  if(on.length)out.push({name:'For the computer',apps:on,pc:true});
  return out;
}
function phoneAppWords(id){
  const a=APPS[id]||{};
  return [a.title,a.desc,(typeof APP_WORDS!=='undefined'&&APP_WORDS[id])||''].join(' ').toLowerCase();
}
function phoneAppsPaint(){
  if(!phoneReady())return;
  const box=phoneEl('ph-apps');if(!box||box.hidden)return;
  const q=PHONE.q.trim().toLowerCase();
  const groups=phoneGroups().map(g=>({name:g.name,mine:g.mine,pc:g.pc,
    apps:q?g.apps.filter(id=>q.split(/\s+/).every(w=>phoneAppWords(id).indexOf(w)>=0)):g.apps})).filter(g=>g.apps.length);
  const body=groups.map(g=>g.pc&&!q&&!PHONE.pc?`<button type="button" class="ph-chip ph-pc" data-pc="1">For the computer, ${g.apps.length} apps</button>`:`<div class="ph-sec">${esc(g.name)}${g.mine?`<span class="ph-safe">${uiIcon('shield',14)}Each runs in its own sandbox</span>`:''}</div>`
      +`<div class="ph-grid">${g.apps.map(id=>phoneTile(id,56)).join('')}</div>`).join('')
    ||`<p class="ph-none">No app matches “${esc(PHONE.q)}”.</p>`;
  const sig=q+'|'+body+'|'+phoneOpenStrip();
  if(!box.querySelector('.ph-q')){
    box.innerHTML=`<header class="ph-top"><div class="ph-hi"><h1>Apps</h1></div>
        <button type="button" class="ph-new" aria-label="Make an app">${uiIcon('plus',20)}</button></header>
      <label class="ph-search">${uiIcon('search',18)}<input class="ph-q" type="search" placeholder="Search your apps" aria-label="Search your apps"
        autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="search"></label>
      <div class="ph-openbox"></div><div class="ph-list"></div>
      <p class="ph-tip">Press and hold an app to see what it may reach.</p>`;
    const inp=box.querySelector('.ph-q');
    inp.value=PHONE.q;
    inp.oninput=()=>{PHONE.q=inp.value;phoneAppsPaint()};
    box.querySelector('.ph-new').onclick=()=>openApp('studio');
    box.dataset.h='';
  }
  if(box.dataset.h===sig)return;
  box.dataset.h=sig;
  const ob=box.querySelector('.ph-openbox');ob.innerHTML=q?'':phoneOpenStrip();phoneOpenWire(ob);
  const list=box.querySelector('.ph-list');list.innerHTML=body;phoneTilesWire(list);
  const pc=list.querySelector('[data-pc]');if(pc)pc.onclick=()=>{PHONE.pc=true;phoneAppsPaint()};
}

/* ---- one app's sheet: what it is, and what it may reach ---- */
function phoneSheetClose(){
  const sh=phoneEl('ph-sheet');
  if(!sh||!PHONE.sheet)return;
  PHONE.sheet='';sh.hidden=true;sh.innerHTML='';
  document.body.classList.remove('ph-sheet-on');
}
async function phoneAppSheet(id){
  const a=APPS[id], sh=phoneEl('ph-sheet');if(!a||!sh)return;
  const mine=String(id).startsWith('ua_'), aid=mine?String(id).slice(3):'';
  PHONE.sheet=id;
  phoneGuard();
  const open=typeof WM!=='undefined'&&(WM.wins.get(id)||(typeof winsOf==='function'&&winsOf(id)[0]));
  const draw=(reach)=>{
    if(PHONE.sheet!==id)return;
    sh.innerHTML=`<div class="phs-scrim"></div><div class="phs-card" role="document">
        <i class="phs-grip" aria-hidden="true"></i>
        <div class="phs-h">${appIcon(id,56)}<div><b>${esc(a.title)}</b><span>${esc(mine?((a.desc&&a.desc!=='user app')?a.desc:'One of your apps'):(a.desc||'Part of Bento'))}</span></div></div>
        <div class="phs-reach">${reach}</div>
        <div class="phs-btns">
          <button type="button" class="pact" data-a="open">Open</button>
          ${mine?'<button type="button" class="endbtn" data-a="perm">Permissions</button><button type="button" class="endbtn" data-a="studio">Edit in App Studio</button>':''}
          ${open?'<button type="button" class="endbtn" data-a="close">Close it</button>':''}
        </div></div>`;
    sh.hidden=false;document.body.classList.add('ph-sheet-on');
    sh.querySelector('.phs-scrim').onclick=()=>{phoneSheetClose();phoneGuard()};
    sh.querySelectorAll('[data-a]').forEach(b=>b.onclick=()=>{
      const act=b.dataset.a;
      phoneSheetClose();
      if(act==='open'){phoneUsed(id);openApp(id)}
      else if(act==='perm')openApp('permissions');
      else if(act==='studio'){if(typeof STUDIO!=='undefined')STUDIO.sel=aid;openApp('studio')}
      else if(act==='close'){const w=WM.wins.get(id)||(typeof winsOf==='function'&&winsOf(id)[0]);if(w)closeWin(w);phoneSync()}
      phoneGuard();
    });
  };
  if(!mine){
    draw(`<p class="phs-line">${uiIcon('shield',16)}<span>This is one of Bento's own apps. What your agents do from it still goes through your permissions.</span></p>`);
    return;
  }
  draw('<p class="phs-line mut">Reading what it may reach…</p>');
  let d=null;
  try{d=await apiJSON('/api/apps/'+encodeURIComponent(aid)+'/manifest')}catch(e){d=null}
  const grants=((d&&d.grants)||[]).filter(g=>!g.revoked);
  const allow=grants.filter(g=>g.effect!=='deny'), deny=grants.filter(g=>g.effect==='deny');
  const say=g=>((typeof pmSay==='function')?pmSay(g):((g.effect==='deny'?'may not ':'may ')+g.action+' '+g.resource))
    .replace(/ in …$/,' anywhere').replace(/\buse llm_generate\*?/,'use the AI').replace(/^may not /,'can\'t ').replace(/^may /,'can ');
  const status=(d&&d.status)||'none';
  draw(`<p class="phs-line">${uiIcon('shield',16)}<span>It runs in a sandbox of its own. It can't see your other apps, your files or your agents unless you allowed it.</span></p>`
    +(d===null?'<p class="phs-line mut">Couldn\'t read its permissions just now.</p>'
      :allow.length?`<div class="phs-sec">It ${allow.length===1?'has one permission':'has '+allow.length+' permissions'}</div><ul class="phs-list">${allow.slice(0,12).map(g=>`<li>${esc(say(g))}</li>`).join('')}</ul>`
        +(allow.length>12?`<p class="phs-line mut">and ${allow.length-12} more, in Permissions.</p>`:'')
      :'<p class="phs-line">You haven\'t allowed it anything yet. It asks you the first time it needs something.</p>')
    +(deny.length?`<div class="phs-sec">Blocked</div><ul class="phs-list no">${deny.slice(0,6).map(g=>`<li>${esc(say(g))}</li>`).join('')}</ul>`:'')
    +(status==='proposed'?'<p class="phs-line warn">It asks for permissions you haven\'t reviewed. Open Permissions to decide.</p>':''));
}

/* ---- More ---- */
function phoneMorePaint(){
  const box=phoneEl('ph-more');if(!box||box.hidden)return;
  const me=(typeof USERS!=='undefined'&&USERS.me)||{};
  const who=(typeof agentName==='function')?agentName():'Bento';
  const brain=(typeof immersiveBrainText==='function')?immersiveBrainText():'';
  const host=(typeof PLATFORM!=='undefined'&&PLATFORM&&PLATFORM.hostname)||location.hostname;
  const ok=id=>APPS[id]&&(typeof zeroAllows!=='function'||zeroAllows(id));
  const row=(a,ic,label,sub)=>`<button type="button" class="ph-row" data-a="${a}">${ic}<span><b>${esc(label)}</b>${sub?`<em>${esc(sub)}</em>`:''}</span>${uiIcon('chevronRight',16)}</button>`;
  const apps=[['settings','Settings','Brains, agents, channels, look'],['permissions','Permissions','What agents and apps may do'],
    ['office','Office','Your team at work'],['mission','Missions','Work that runs on its own'],['files','Files',''],['store','Store','Apps, skills and tools']]
    .filter(r=>ok(r[0]));
  const html=`<header class="ph-top"><div class="ph-hi"><h1>More</h1></div></header>
    <div class="ph-id">${typeof avatarImg==='function'?avatarImg('@agent','ph-face'):''}
      <span><b>${esc(who)}</b><em>${esc([me.multiuser?(me.display||me.name||''):'',host,brain].filter(Boolean).join(' · '))}</em></span></div>
    ${phoneInstallCard(true)}
    ${typeof pushCard==='function'&&!(typeof zeroFace==='function'&&zeroFace())?'<div id="ph-push"></div>':''}
    <div class="ph-rows">${apps.map(r=>row('app:'+r[0],appIcon(r[0],34),r[1],r[2])).join('')}</div>
    <div class="ph-rows">
      ${row('notif',`<span class="ph-ric">${typeof svgBell==='function'?svgBell(18):''}</span>`,'Notifications','')}
      ${row('voice',`<span class="ph-ric">${uiIcon('mic',18)}</span>`,'Talk to '+who,'Voice mode')}
      ${(typeof USERS!=='undefined'&&USERS.lock)?row('lock',`<span class="ph-ric">${uiIcon('shield',18)}</span>`,'Lock','Your password brings it back'):''}
      ${me.multiuser?row('out',`<span class="ph-ric">${uiIcon('arrowLeft',18)}</span>`,'Sign out',me.display||me.name||''):''}
    </div>
    <div class="ph-rows">
      <div class="ph-row ph-sw"><span class="ph-ric">${uiIcon('grid',18)}</span><span><b>Desktop layout</b><em>The full desktop, made narrow</em></span>
        <label class="psw"><input type="checkbox" id="ph-desk" aria-label="Use the desktop layout on this phone"><i></i></label></div>
    </div>`;
  if(box.dataset.h===html)return;
  box.dataset.h=html;box.innerHTML=html;
  phoneInstallWire(box);
  if(phoneEl('ph-push'))pushCard(phoneEl('ph-push'),true);   // 06e-push.js
  box.querySelectorAll('.ph-row[data-a]').forEach(b=>b.onclick=()=>{
    const a=b.dataset.a;
    if(a.startsWith('app:'))openApp(a.slice(4));
    else if(a==='notif'){if(typeof openNotifPanel==='function')openNotifPanel().then(phoneGuard)}
    else if(a==='voice'){if(typeof jarvisMode==='function')jarvisMode(true)}
    else if(a==='lock'){if(typeof lockDesktop==='function')lockDesktop()}
    else if(a==='out'){if(typeof usersSignOut==='function')usersSignOut()}
  });
  // the whole row is the target: the switch itself is 40x23
  const sw=box.querySelector('#ph-desk'), swRow=box.querySelector('.ph-sw');
  const go=()=>{phoneLayout(false);
    toast('This phone now shows the desktop layout. The power menu has Phone layout to come back.',{label:'Undo',go:()=>phoneLayout(true)})};
  if(sw)sw.onchange=()=>{if(sw.checked)go()};
  if(swRow)swRow.onclick=e=>{if(e.target.closest('.psw'))return;sw.checked=true;go()};
}

/* ---- news: badges and Home follow what happens ---- */
function phoneNews(load){
  if(!phoneReady())return;
  clearTimeout(PHONE.newsT);
  PHONE.newsT=setTimeout(async()=>{
    if(load&&typeof briefLoad==='function'){try{await briefLoad();if(typeof goalsList==='function')await goalsList()}catch(e){}}
    // a step waiting for a yes is Home's (its card opens it); what a mission filed is the Brief's
    const wt=phoneWaiting(), n=wt.brief;
    const b=document.querySelector('#ptabs button[data-t="brief"] .pt-badge');
    if(b){b.hidden=!n;b.textContent=n>9?'9+':String(n)}
    const h=document.querySelector('#ptabs button[data-t="home"] .pt-badge');
    if(h){h.hidden=!wt.approvals;h.textContent=wt.approvals>9?'9+':String(wt.approvals)}
    const c=document.querySelector('#ptabs button[data-t="chat"] .pt-badge');
    const run=(typeof RUNNING!=='undefined')?RUNNING.size:0;
    if(c){c.hidden=!run;c.textContent='';c.classList.toggle('live',!!run)}
    if(PHONE.tab==='home'&&!phoneTop())phoneHomePaint();
  },120);
}

/* ---- the keyboard: the tab bar gets out of its way ---- */
/* "The keyboard is up" is a field in focus and a viewport shorter than it was with none.
   Comparing with innerHeight is not enough: this page asks the browser to resize the layout
   for the keyboard (interactive-widget), so on Android both shrink together. */
function phoneKeyboard(){
  const vv=window.visualViewport;if(!vv)return;
  const typing=()=>{const a=document.activeElement;
    return !!a&&(a.isContentEditable||/^(INPUT|TEXTAREA|SELECT)$/.test(a.tagName)&&!/^(checkbox|radio|range|button|submit)$/.test(a.type||''))};
  const set=()=>{
    if(typeof PHONE!=='object'||!PHONE||!phoneOn())return;
    if(!typing()){PHONE.h0=vv.height;document.body.classList.remove('ph-kb');return}
    document.body.classList.toggle('ph-kb',vv.height<(PHONE.h0||vv.height)-140);
  };
  vv.addEventListener('resize',set);
  document.addEventListener('focusout',()=>setTimeout(set,60));
}
phoneKeyboard();
