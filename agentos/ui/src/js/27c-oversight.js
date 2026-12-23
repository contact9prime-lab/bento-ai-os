/* ================= Oversight: what is working, who can reach what, what needs you =================
   The page of agentos/oversight.py. One answer (/api/oversight) drawn as five places:
   Overview (the headline, the pause on every agent, each system in one line), Access (one
   row for everything that can act here), Findings (what the rules found, each with the one
   thing to do), Activity (what the gate decided lately) and Reports (the schedule, and what
   changed between two kept reports).

   Nothing here decides anything. The rules are the server's, the numbers are read from
   records it already keeps, and the two stops (hold one thing, pause every agent) are
   routes a person presses. A fix that revokes rules has no route of its own, so it is a
   door into Permissions.

   GUI: this. TUI: `bento oversight` (the same snapshot, with the server down). SUI: this
   page, no native process, nothing touching the compositor. A Zero has no Oversight: its
   hub is where its access is decided (ZERO_APPS in 00k-zeroface.js leaves it out).

   Every name, line and reason is somebody's words (an app's publisher, a linked team,
   another machine): each goes through esc() or textContent on the way to the page, and
   nothing from the server is put inside a script string (clicks are read from data-*).
   State is `var`: 09-websocket.js calls oversightPulse() and loads first. */
var OVERSIGHT={tab:'overview',d:null,scope:'mine',q:'',kind:'',busy:'',ask:null,reports:null,rep:null,paused:null,told:{},err:'',seq:0};

/* drawn here, nothing copied: 24x24, stroke only */
var OV_IC={
  overview:'<path d="M12 3 5 5.600v5.400c0 4.300 2.900 7.900 7 9.600 4.100-1.700 7-5.300 7-9.600V5.600z"/><path d="M8 12.200h2l1.300-2.600 1.800 4.800 1.200-2.200H16"/>',
  access:'<circle cx="8" cy="12" r="3.500"/><path d="M11.500 12H21M17 12v3M20 12v2"/>',
  findings:'<path d="M5 21V4M5 4h12l-2.200 4 2.200 4H5"/>',
  activity:'<path d="M5 20v-9M10.500 20V5M16 20v-6M2.500 20h19"/>',
  exposure:'<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c2.600 2.600 3.900 5.600 3.900 9S14.600 18.400 12 21c-2.600-2.600-3.900-5.600-3.900-9S9.400 5.600 12 3z"/>',
  reports:'<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
  ok:'<circle cx="12" cy="12" r="9"/><path d="M8 12.500l2.800 2.800L16 9.500"/>',
  note:'<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.010"/>',
  warn:'<path d="M12 4 2.800 19.500h18.400z"/><path d="M12 10v4M12 17h.010"/>',
  bad:'<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>',
  off:'<circle cx="12" cy="12" r="9"/><path d="M8 12h8"/>',
  unknown:'<circle cx="12" cy="12" r="9"/><path d="M9.600 9.500a2.500 2.500 0 1 1 3.600 2.200c-.800.400-1.200 1-1.200 1.800M12 17h.010"/>',
  critical:'<path d="M8.200 3h7.600L21 8.200v7.600L15.800 21H8.200L3 15.800V8.200z"/><path d="M12 8v5M12 16h.010"/>',
  medium:'<path d="M12 3l9 9-9 9-9-9z"/><path d="M12 9v4M12 16h.010"/>',
  low:'<circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="2.500"/>',
  pause:'<path d="M9 5v14M15 5v14"/>',
  play:'<path d="M7 5l12 7-12 7z"/>',
  held:'<rect x="5" y="11" width="14" height="9" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  door:'<path d="M7 17 17 7M9 7h8v8"/>',
  refresh:'<path d="M20 11a8 8 0 0 0-14.300-4.300L4 8.500M4 4v4.500h4.500M4 13a8 8 0 0 0 14.300 4.300L20 15.500M20 20v-4.500h-4.500"/>'};
OV_IC.high=OV_IC.warn;OV_IC.info=OV_IC.note;
function ovIc(n,cls){return `<svg class="ov-ic ${cls||''}" viewBox="0 0 24 24" aria-hidden="true">${OV_IC[n]||''}</svg>`}

/* never colour alone: every state and every level is an icon and a word */
var OV_STATE={ok:'OK',note:'Note',warn:'Warning',bad:'Problem',off:'Off',unknown:'Unknown'};
var OV_LEVEL={critical:'Critical',high:'High',medium:'Medium',low:'Low',info:'Info'};
var OV_LEVELS=['critical','high','medium','low','info'];
function ovState(s){const k=OV_STATE[s]?s:'unknown';return `<span class="ov-st ov-st-${k}">${ovIc(k)}<b>${OV_STATE[k]}</b></span>`}
function ovLevel(l){const k=OV_LEVEL[l]?l:'info';return `<span class="ov-st ov-lv-${k}">${ovIc(k)}<b>${OV_LEVEL[k]}</b></span>`}

/* ---- doors: one function, and three tables a test reads ----
   A door is "app:<id>", "app:permissions:<tab>", "settings:<tab>" or "settings:<tab>:<section>".
   oversight.py names tabs by the word on screen; these tables turn each into the id the page
   uses, so a door that names nothing real goes nowhere and says so. */
var OV_APPS={mcp:'mcp',mission:'jobs',permissions:'permissions',users:'users'};
var OV_PERM_TABS={ledger:'ledger',quarantine:'quarantine'};
var OV_SETTINGS={providers:'ai',agents:'agent',channels:'channels',network:'network',permissions:'permissions',system:'system',accounts:'accounts'};
var OV_SUBS={'permissions:Security':'Security','system:Backup':'Backup & cloud','system:Encryption':'Encryption'};
/* a door whose thing lives in another app */
var OV_ELSEWHERE={'system:Remote access':()=>{
  if(typeof SYS!=='undefined'&&typeof SYS_TABS!=='undefined')SYS.tab=Math.max(0,SYS_TABS.indexOf('Remote access'));
  const had=typeof winsOf==='function'&&winsOf('syssettings').length;
  openApp('syssettings');if(had)refreshApp('syssettings')}};
var OV_NAMES={'oversight:connections':'Connections','app:mcp':'MCP Servers','app:mission':'Missions','app:permissions':'Permissions','app:permissions:ledger':'the Ledger',
  'app:permissions:quarantine':'Quarantine','oversight:exposure':'Exposure','app:users':'Users','settings:system:Remote access':'Remote access','oversight:pause':'the pause'};
function ovDoorName(door){return OV_NAMES[door]||(String(door||'').startsWith('settings:')?'Settings':'it')}
function ovGo(door){
  const p=String(door||'').split(':'),k=p[0],a=p[1]||'',b=p.slice(2).join(':');
  if(k==='oversight'&&a==='exposure'){OVERSIGHT.tab='exposure';openApp('oversight');ovPaint();return true}
  if(k==='oversight'&&a==='connections'){OVERSIGHT.tab='connections';openApp('oversight');ovPaint();return true}
  if(k==='oversight'){OVERSIGHT.tab='overview';if(a==='pause'&&!OVERSIGHT.paused)OVERSIGHT.ask={t:'pause'};openApp('oversight');ovPaint();return true}
  if(k==='app'){
    const id=OV_APPS[a];if(!id)return false;
    if(id==='permissions'&&b){if(!OV_PERM_TABS[b]||typeof permGo!=='function')return false;permGo(OV_PERM_TABS[b]);return true}
    openApp(id);return true}
  if(k==='settings'){
    const key=a+(b?':'+b:'');
    if(OV_ELSEWHERE[key]){OV_ELSEWHERE[key]();return true}
    const tab=OV_SETTINGS[a];if(!tab||typeof placeSettings!=='function')return false;
    placeSettings(tab,b?(OV_SUBS[key]||b):undefined)();return true}
  return false;
}

function ovWin(){return (typeof winsOf==='function'?winsOf('oversight'):[])[0]}
function ovBody(){const w=ovWin();return w&&w.el.querySelector('.wbody')}
async function ovApi(path,method,body){
  const o={method:method||'GET'};
  if(body!==undefined){o.headers={'Content-Type':'application/json'};o.body=JSON.stringify(body)}
  return apiJSON(path,o);
}
async function ovDo(label,fn){          /* one action at a time, and a failure is a sentence */
  if(OVERSIGHT.busy)return;
  OVERSIGHT.busy=label;ovPaint();
  try{await fn()}catch(e){toast(e.message||String(e),{kind:'err'})}
  OVERSIGHT.busy='';await ovLoad();
}
function ovAgo(t){
  if(!t)return 'never';
  const s=Math.max(0,Date.now()/1000-t);
  return s<90?'just now':s<3600?Math.round(s/60)+' min ago':s<172800?Math.round(s/3600)+' h ago':Math.round(s/86400)+' days ago';
}
function ovWhen(t){try{return new Date(t*1000).toLocaleString([], {dateStyle:'medium',timeStyle:'short'})}catch(e){return ''}}
function ovN(n,one,many){n=n|0;return n.toLocaleString()+' '+(n===1?one:(many||one+'s'))}
/* "11 of 20 working" read as nine broken when seven were only switched off: each count says what it is */
function ovWorkingLine(d,sys){
  const off=sys.filter(x=>x.state==='off').length,look=sys.filter(x=>x.state==='warn'||x.state==='bad'||x.state==='unknown').length;
  return `${(d.working|0)} working`+(look?`, ${look} to look at`:'')+(off?`, ${off} switched off`:'')+'.';
}
function ovMe(){try{return (USERS&&USERS.me&&USERS.me.id)||''}catch(e){return ''}}
function ovMine(x){return !x.owner||x.owner===ovMe()}       /* in the every-account view: is this row my own */

/* ---- the socket: something of mine changed ---- */
function oversightPulse(ev){
  ev=ev||{};
  if('paused' in ev)ovPausedSet(ev.paused?(OVERSIGHT.paused||true):null);
  const fresh=(ev.new||[]).filter(f=>f&&f.id&&!OVERSIGHT.told[f.id]);
  if(fresh.length){
    fresh.forEach(f=>{OVERSIGHT.told[f.id]=1});
    const urgent=fresh.some(f=>f.level==='critical'||f.level==='high');
    toast(fresh.length===1?'Oversight: '+String(fresh[0].title||''):'Oversight: '+fresh.length+' new findings',
      {kind:urgent?'warn':'info',ms:9000,label:'Review',go:()=>{OVERSIGHT.tab='findings';openApp('oversight');ovPaint()}});
  }
  if(ev.report)OVERSIGHT.reports=null;
  if(!ovBody())return;
  clearTimeout(OVERSIGHT._t);OVERSIGHT._t=setTimeout(ovLoad,250);
}

/* ---- the pill: agents are paused, said on the desktop even with the app closed ----
   Fed by the socket's event, by the app when it is open, and by /api/platform at start
   when the server puts `agents_paused` there (loadPlatform calls ovPausedSet). No poll. */
function ovPausedSet(p){
  OVERSIGHT.paused=p?(typeof p==='object'?p:(OVERSIGHT.paused||{on:true})):null;
  ovPill();
}
function ovPill(){
  let el=document.getElementById('ov-paused');
  if(!OVERSIGHT.paused){if(el)el.remove();return}
  if(el)return;
  el=document.createElement('div');el.id='ov-paused';el.setAttribute('role','status');
  const open=document.createElement('button');open.type='button';open.className='ovp-open';
  open.innerHTML=ovIc('pause');
  const t=document.createElement('span');t.textContent='Agents are paused';open.appendChild(t);
  open.onclick=()=>{OVERSIGHT.tab='overview';openApp('oversight');ovPaint()};
  const go=document.createElement('button');go.type='button';go.className='ovp-go';go.textContent='Resume';
  go.onclick=()=>ovResume();
  el.appendChild(open);el.appendChild(go);document.body.appendChild(el);
}
async function ovResume(){
  if(OVERSIGHT.busy)return;
  OVERSIGHT.busy='resume';ovPaint();
  try{
    let d=OVERSIGHT.d;
    if(!d||!d.paused)d=await ovApi('/api/oversight');        /* the pill may be all that is open */
    const p=d.paused;
    if(!p)ovPausedSet(null);
    else if(p.scope==='machine'&&!d.can_machine)toast('Only an admin can resume every account’s agents.',{kind:'warn'});
    else{
      const r=await ovApi('/api/oversight/pause','PUT',{on:false,machine:p.scope==='machine'});
      ovPausedSet(r.paused||null);
      toast(r.paused?'Your own agents are still paused.':'Agents are running again.',{kind:r.paused?'warn':'ok'});
    }
  }catch(e){toast(e.message||String(e),{kind:'err'})}
  OVERSIGHT.busy='';await ovLoad();
}

/* ---- the window ---- */
async function renderOversight(body,w){
  stopWinTicks(w);
  body.style.cssText='padding:0;height:100%';
  /* a repaint asked by somebody else (09c-live.js) keeps what is on screen until the answer is in */
  if(!body.querySelector('.ov'))body.innerHTML='<div class="ov"><div class="mut" style="padding:24px">loading…</div></div>';
  if(!body._ovWired){body._ovWired=true;
    body.addEventListener('click',ovClick);
    body.addEventListener('input',ovInput);
    body.addEventListener('change',ovChange);
    body.addEventListener('keydown',ovKey);
    body.addEventListener('mouseover',ovTip);body.addEventListener('focusin',ovTip);
    body.addEventListener('mouseout',ovTipOff);body.addEventListener('focusout',ovTipOff)}
  await ovLoad();
  /* once a minute while the window can be seen; winTick sleeps it otherwise */
  winTick(w,ovLoad,60000,{now:false,key:'poll'});
}
async function ovLoad(){
  const body=ovBody();if(!body)return;
  const seq=++OVERSIGHT.seq;
  try{
    let d;
    try{d=await ovApi('/api/oversight'+(OVERSIGHT.scope==='everyone'?'?scope=everyone':''))}
    catch(e){if(OVERSIGHT.scope!=='everyone')throw e;
      OVERSIGHT.scope='mine';d=await ovApi('/api/oversight')}      /* no longer an admin: back to my own */
    if(seq!==OVERSIGHT.seq)return;
    OVERSIGHT.d=d;OVERSIGHT.err='';
    ovPausedSet(d.paused||null);
  }catch(e){
    if(seq!==OVERSIGHT.seq)return;
    OVERSIGHT.err=e.message||String(e);
    if(!OVERSIGHT.d){const box=body.querySelector('.ov');
      if(box)box.innerHTML=`<div class="errmsg" style="margin:16px"><span>${esc(OVERSIGHT.err)}</span><button class="endbtn" data-ov="retry">Try again</button></div>`;
      return}
  }
  if(OVERSIGHT.tab==='reports'&&!OVERSIGHT.reports)await ovReportsLoad();
  ovPaint();
}
async function ovReportsLoad(){
  try{OVERSIGHT.reports=(await ovApi('/api/oversight/reports')).reports||[]}
  catch(e){OVERSIGHT.reports=OVERSIGHT.reports||[];toast(e.message||String(e),{kind:'err'})}
}
async function ovTab(t){
  OVERSIGHT.tab=t;OVERSIGHT.ask=null;ovPaint();
  const pane=(ovBody()||document).querySelector('.ov-pane');if(pane)pane.scrollTop=0;
  if(t==='reports'){await ovReportsLoad();ovPaint()}
}

function ovPaint(){
  const body=ovBody(),d=OVERSIGHT.d;if(!body||!d)return;
  const box=body.querySelector('.ov');if(!box)return;
  /* keep what is being typed: a repaint must not eat a half-written reason */
  const keep={};box.querySelectorAll('[data-keep]').forEach(el=>{keep[el.id]={v:el.value,f:document.activeElement===el,s:el.selectionStart}});
  const sc=(box.querySelector('.ov-pane')||{}).scrollTop||0;
  const c=d.counts||{},open=(c.critical|0)+(c.high|0)+(c.medium|0)+(c.low|0);
  const tabs=[['overview','Overview'],['access','Access',(d.principals||[]).length],['findings','Findings',open],['exposure','Exposure'],['connections','Connections',((d.connections||{}).waiting|0)],['activity','Activity'],['reports','Reports']];
  box.innerHTML=`<div class="ov-g">
    <nav class="ov-rail" aria-label="Oversight">
      <div class="ov-tabs">${tabs.map(([id,l,n])=>`<button class="${OVERSIGHT.tab===id?'on':''}" ${OVERSIGHT.tab===id?'aria-current="page"':''} data-ov="tab" data-t="${id}">${ovIc(id)}<span>${l}</span>${n?`<small>${n|0}</small>`:''}</button>`).join('')}</div>
      <div class="ov-foot"><span>Checked</span><b>${esc(ovAgo(d.at))}</b>
        <button class="endbtn" data-ov="refresh" ${OVERSIGHT.busy?'disabled':''}>${ovIc('refresh')}Check again</button></div>
    </nav>
    <div class="ov-pane">${ovPausedHTML(d)}${OVERSIGHT.err?`<div class="ov-warnline">${ovIc('warn')}<span>Could not check again. ${esc(OVERSIGHT.err)}</span></div>`:''}
      ${({overview:ovOverview,access:ovAccess,findings:ovFindings,exposure:ovExposure,connections:ovConnections,activity:ovActivity,reports:ovReports})[OVERSIGHT.tab](d)}</div></div>`;
  if(OVERSIGHT.tab==='connections')nwAfterPaint(box);
  for(const id in keep){const el=box.querySelector('#'+id);if(el){el.value=keep[id].v;if(keep[id].f){el.focus();try{el.setSelectionRange(keep[id].s,keep[id].s)}catch(e){}}}}
  const pane=box.querySelector('.ov-pane');if(pane)pane.scrollTop=sc;
  /* a report just opened or kept: bring it into view, once */
  const card=OVERSIGHT._show&&pane&&pane.querySelector('.ov-rep');
  if(card){OVERSIGHT._show=false;pane.scrollTop=Math.max(0,card.offsetTop-pane.offsetTop-12)}
  const first=box.querySelector('[data-first]');
  if(first&&OVERSIGHT._focus){OVERSIGHT._focus=false;first.focus()}
}

/* ---- paused: said at the top of every tab ---- */
function ovPausedHTML(d){
  const p=d.paused;if(!p)return '';
  const machine=p.scope==='machine';
  const where=machine&&d.scope!=='machine'?'Every account’s agents are paused.':machine?'Every agent on this machine is paused.':'Your agents are paused.';
  const who='Paused'+(p.by?' by '+p.by:'')+(p.at?(p.by?', ':' ')+ovAgo(p.at):'')+'.';
  const may=!machine||d.can_machine;
  return `<div class="ov-paused" role="status">${ovIc('pause')}
    <div class="grow"><b>${where}</b>
      <span>${esc(who)}${p.reason?' Reason: '+esc(p.reason):''}</span>
      <span>Nothing runs until somebody resumes them.${may?'':' An admin can do that.'}</span></div>
    ${may?`<button class="pact" data-ov="resume" ${OVERSIGHT.busy?'disabled':''}>${OVERSIGHT.busy==='resume'?'Resuming…':'Resume'}</button>`:''}</div>`;
}

/* ---- Overview ---- */
function ovOverview(d){
  const c=d.counts||{},sys=d.systems||[];
  const head={attention:['bad','Needs you'],review:['note','Worth a look'],ok:['ok','All clear']}[d.state]||['unknown','Unknown'];
  let h=`<section class="ov-head ov-is-${head[0]}">
    <div class="ov-headmark">${ovIc(head[0])}</div>
    <div class="grow"><span class="ov-k">${head[1]}</span><h1>${esc(d.line||'')}</h1>
      <div class="ov-counts">${OV_LEVELS.map(l=>`<button class="ov-count${(c[l]|0)?'':' zero'}" data-ov="tab" data-t="findings" title="Open the findings">${ovIc(l)}<b>${c[l]|0}</b><span>${OV_LEVEL[l]}</span></button>`).join('')}</div>
      <span class="mut">${ovWorkingLine(d,sys)} Checked ${esc(ovAgo(d.at))}.</span></div>
  </section>`;
  h+=ovPauseCard(d);
  ['Protection','Data','Doors','Services'].forEach(g=>{
    const rows=sys.filter(s=>s.group===g);if(!rows.length)return;
    h+=`<h2 class="ov-sec">${g}</h2><div class="ov-list">${rows.map(s=>`<div class="ov-sys">
      <span class="ov-stc">${ovState(s.state)}</span>
      <div class="grow"><b>${esc(s.name)}</b><span>${esc(s.line||'')}</span></div>
      ${s.door&&s.door!=='oversight:pause'?`<button class="endbtn" data-ov="go" data-d="${esc(s.door)}" aria-label="Open ${esc(ovDoorName(s.door))} for ${esc(s.name)}">Open</button>`:''}</div>`).join('')}</div>`;
  });
  return h;
}
function ovPauseCard(d){
  if(d.paused)return '';
  const accounts=d.scope!=='machine';            /* a machine with no accounts has one pause */
  const a=OVERSIGHT.ask&&OVERSIGHT.ask.t==='pause';
  const title=accounts&&!d.can_machine?'Pause my agents':'Pause every agent';
  if(!a)return `<section class="ov-card ov-pausecard">${ovIc('pause')}
    <div class="grow"><b>${title}</b><span class="mut">They stop at their next step and stay stopped until you resume them.</span></div>
    <button class="endbtn ov-danger" data-ov="pause?">${title}…</button></section>`;
  return `<section class="ov-card ov-pausecard open">${ovIc('pause')}
    <div class="grow"><b>${title}?</b>
      <span class="mut">Chats, missions and schedules stop at their next step. Nothing is lost.</span>
      ${accounts&&d.can_machine?`<div class="seg ov-seg" role="group" aria-label="Whose agents">
        <button class="${OVERSIGHT.ask.machine?'':'on'}" data-ov="pause-scope" data-s="">My agents</button>
        <button class="${OVERSIGHT.ask.machine?'on':''}" data-ov="pause-scope" data-s="1">Every account</button></div>`:''}
      <label class="ov-l">Why (optional)<input id="ov-reason" data-keep data-first data-enter="pause" maxlength="300" placeholder="So the others know"></label>
      <div class="ov-row"><button class="endbtn" data-ov="cancel">Cancel</button>
        <button class="pact ov-danger" data-ov="pause" ${OVERSIGHT.busy?'disabled':''}>${OVERSIGHT.busy==='pause'?'Pausing…':'Pause them'}</button></div></div></section>`;
}

/* ---- Access: who can reach what ---- */
var OV_KINDS=[['user','Your agent'],['subagent','Specialists'],['app','Apps'],['flow','Missions'],['team','Linked teams and devices'],
  ['peer','Shared keys'],['client','Connected AI apps'],['pool','Community'],['chat','Phone chats'],['hook','Webhooks'],['account','Accounts']];
var OV_EXPO={secret:'Secret',site:'Website',folder:'Folder',program:'Program',service:'Service'};
function ovReachChip(x){
  if(x.wide)return `<span class="ov-chip wide">${ovIc('warn')}${esc(x.family)}: anything</span>`;
  const parts=[];if(x.allow)parts.push(x.allow|0);if(x.deny)parts.push((x.deny|0)+' blocked');
  return `<span class="ov-chip">${esc(x.family)} <b>${esc(parts.join(', '))}</b></span>`;
}
function ovHoldForm(enter){
  return `<div class="ov-ask"><label class="ov-l">Why are you holding it? (optional)<input id="ov-reason" data-keep data-first data-enter="${enter}" maxlength="300" placeholder="Shown wherever it is refused"></label>
    <div class="ov-row"><button class="endbtn" data-ov="cancel">Cancel</button>
      <button class="pact ov-danger" data-ov="${enter}" ${OVERSIGHT.busy?'disabled':''}>${OVERSIGHT.busy==='hold'?'Holding…':'Hold it'}</button></div></div>`;
}
function ovAccessRow(r,every){
  const a=OVERSIGHT.ask,asking=a&&a.t==='hold'&&!a.f&&a.k===r.key&&(a.o||'')===(r.owner||'');
  const tools=r.tools||[],at=`data-k="${esc(r.key)}" data-o="${esc(r.owner||'')}"`;
  const used=[r.last?'Last used '+ovAgo(r.last):'Not used in 30 days'];
  if(r.n7)used.push(ovN(r.n7,'decision')+' in 7 days'+(r.denied7?', '+(r.denied7|0)+' refused':''));
  if(r.in_missions)used.push(r.kind==='flow'?'holds '+ovN(r.in_missions,'permission')+' while on':(r.in_missions|0)+' more inside missions');
  if(r.granted_at)used.push('first allowed '+ovAgo(r.granted_at));
  if(r.hands&&r.hands!=='default')used.push('hands: '+r.hands);
  if(r.autonomy)used.push('autonomy: '+r.autonomy);
  return `<article class="ov-p${r.held?' held':''}">
    <header><div class="grow"><b>${esc(r.name||r.id||r.kind)}</b>
        <span class="ov-tag">${esc(r.what||'')}</span>${every&&r.owner_name?`<span class="ov-tag who">${esc(r.owner_name)}</span>`:''}
        ${r.held?`<span class="ov-st ov-st-bad">${ovIc('held')}<b>Held</b></span>`:''}</div>
      <div class="ov-acts">
        ${r.held?`<button class="pact" data-ov="release" data-q="${esc(r.held.id)}" data-o="${esc(r.owner||'')}" ${OVERSIGHT.busy?'disabled':''}>Release</button>`
          :r.holdable?`<button class="endbtn ov-danger" data-ov="hold?" ${at}>Hold…</button>`:''}
        ${r.door?`<button class="endbtn" data-ov="go" data-d="${esc(r.door)}" aria-label="Open ${esc(ovDoorName(r.door))} for ${esc(r.name||'')}">Open</button>`:''}</div></header>
    <p>${esc(r.words||'')}</p>
    ${r.held?`<p class="ov-heldline">Held ${esc(ovAgo(r.held.at))}${r.held.reason?': '+esc(r.held.reason):''}. Nothing it asks for runs until it is released.</p>`:''}
    ${(r.reach||[]).length||tools.length?`<div class="ov-chips">${(r.reach||[]).map(ovReachChip).join('')}${tools.slice(0,8).map(t=>`<span class="ov-chip ov-tool">${esc(t)}</span>`).join('')}${tools.length>8?`<span class="ov-chip">${tools.length-8} more tools</span>`:''}</div>`:''}
    <div class="ov-meta">${esc(used.join(' · '))}</div>
    ${asking?ovHoldForm('hold'):''}
  </article>`;
}
function ovAccess(d){
  const every=d.scope==='everyone',q=OVERSIGHT.q.trim().toLowerCase();
  const all=d.principals||[];
  const hit=r=>!q||[r.name,r.what,r.words,r.owner_name,r.id].concat(r.tools||[]).some(x=>String(x||'').toLowerCase().includes(q));
  const groups=OV_KINDS.map(([k,l])=>[k,l,all.filter(r=>r.kind===k)]).filter(g=>g[2].length);
  const other=all.filter(r=>!OV_KINDS.some(k=>k[0]===r.kind));
  if(other.length)groups.push(['other','Other',other]);
  if(OVERSIGHT.kind&&!groups.some(g=>g[0]===OVERSIGHT.kind))OVERSIGHT.kind='';
  let h=`<h1 class="ov-title">Who can reach what</h1>
    <div class="ov-tools">
      <label class="ov-vh" for="ov-q">Filter by name, tool or account</label>
      <input id="ov-q" data-keep type="search" placeholder="Filter by name, tool or account" value="${esc(OVERSIGHT.q)}">
      ${d.can_everyone?`<div class="seg ov-seg" role="group" aria-label="Whose access">
        <button class="${every?'':'on'}" data-ov="scope" data-s="mine">Mine</button>
        <button class="${every?'on':''}" data-ov="scope" data-s="everyone">Every account</button></div>`:''}
    </div>
    <div class="ov-kinds" role="group" aria-label="Kind">
      <button class="${OVERSIGHT.kind?'':'on'}" data-ov="kind" data-kd="">All <small>${all.length}</small></button>
      ${groups.map(([k,l,rows])=>`<button class="${OVERSIGHT.kind===k?'on':''}" data-ov="kind" data-kd="${k}">${l} <small>${rows.length}</small></button>`).join('')}</div>`;
  let shown=0;
  groups.forEach(([k,l,rows])=>{
    if(OVERSIGHT.kind&&OVERSIGHT.kind!==k)return;
    rows=rows.filter(hit);if(!rows.length)return;
    shown+=rows.length;
    h+=`<h2 class="ov-sec">${l} <span class="mut">${rows.length}</span></h2>${rows.map(r=>ovAccessRow(r,every)).join('')}`;
  });
  if(!shown)h+=`<div class="ov-empty">${ovIc('access')}<span>Nothing matches that filter.</span></div>`;
  const ex=(d.exposures||[]).filter(e=>!q||[e.name,e.words,e.owner_name].some(x=>String(x||'').toLowerCase().includes(q)));
  h+=`<h2 class="ov-sec">Works with nobody there <span class="mut">${ex.length}</span></h2>`;
  h+=ex.length?`<div class="ov-list">${ex.map(e=>`<div class="ov-sys">
      <span class="ov-stc"><span class="ov-tag">${esc(OV_EXPO[e.kind]||e.kind||'')}</span></span>
      <div class="grow"><b>${esc(e.name||'')}${every&&e.owner_name?` <span class="ov-tag who">${esc(e.owner_name)}</span>`:''}</b><span>${esc(e.words||'')}</span></div>
      ${e.door?`<button class="endbtn" data-ov="go" data-d="${esc(e.door)}" aria-label="Open ${esc(ovDoorName(e.door))} for ${esc(e.name||'')}">Open</button>`:''}</div>`).join('')}</div>`
    :`<p class="mut">No secret, signed-in site, shared folder or tool server keeps working on its own.</p>`;
  return h;
}

/* ---- Exposure: what the network sees, and what agents reach on the disk ----
   Every row is measured on the server (exposure.py): the sockets this process holds, whether a
   firewall is on, and the folders the jail and the file tools allow. Ports and the firewall are
   the machine's, so an admin's; everybody sees their own folders. */
function ovExposure(d){
  const x=d.exposure||{},r=x.reach,ports=x.ports,fw=x.firewall;
  let h=`<h1 class="ov-title">Exposure</h1>`;
  if(ports){
    const rows=ports.ports||[],net=rows.filter(p=>p.scope==='network');
    h+=`<h2 class="ov-sec">What the network sees ${ports.known?`<span class="mut">${rows.length}</span>`:''}</h2>`;
    if(!ports.known)h+=`<p class="mut">${esc(ports.why||'Not known here.')}</p>`;
    else h+=`<div class="ov-ports" role="table" aria-label="Ports Bento listens on">
      <div class="ov-prow ov-phead" role="row"><span role="columnheader">Port</span><span role="columnheader">What it is</span><span role="columnheader">Who can reach it</span><span role="columnheader"></span></div>
      ${rows.map(p=>`<div class="ov-prow" role="row"><span role="cell"><b>${esc(String(p.proto).toUpperCase())} ${p.port|0}</b></span>
        <span role="cell">${esc(p.name||'')}</span>
        <span role="cell">${p.scope==='network'?`<span class="ov-st ov-st-warn">${ovIc('warn')}<b>${p.addr==='0.0.0.0'||p.addr==='::'?'Every network':esc(p.addr)}</b></span>`:`<span class="ov-st ov-st-ok">${ovIc('ok')}<b>This computer</b></span>`}</span>
        <span role="cell" class="ov-pfix">${p.fix?`<button class="${p.fix.to==='local'||p.fix.to==='off'?'pact':'endbtn'}" data-ov="door" data-k="${esc(p.fix.kind)}" data-to="${esc(p.fix.to)}" title="${esc(p.fix.words||'')}" ${OVERSIGHT.busy?'disabled':''}>${OVERSIGHT.busy==='door:'+p.fix.kind?'Changing…':esc(p.fix.label)}</button>`:''}</span></div>`).join('')}</div>
      <p class="mut">${net.length?`${ovN(net.length,'port')} other machines can reach. Anything they send still has to get past the sign-in.`:'Nothing here can be reached from another machine.'}</p>`;
  }
  if(fw){
    const st={on:'ok',off:'warn',unknown:'unknown'}[fw.state]||'unknown';
    h+=`<h2 class="ov-sec">Firewall</h2><div class="ov-list"><div class="ov-sys"><span class="ov-stc">${ovState(st)}</span>
      <div class="grow"><b>${esc(fw.kind||'Firewall')}</b><span>${esc(fw.words||'')}</span>
      ${(x.commands||[]).length?`<span class="mut">Run these in a terminal on this computer. Bento doesn't switch a firewall on for you, because a wrong rule can lock you out of SSH.</span>
        <pre class="ov-cmd">${(x.commands||[]).map(esc).join('\n')}</pre>`:''}</div></div></div>`;
  }
  if(r){
    const can=d.machine||d.can_machine;
    h+=`<h2 class="ov-sec">What agents reach on this disk</h2>
    <section class="ov-card ov-jail">${ovIc(r.strict?'ok':'note')}
      <div class="grow"><b>${r.strict?'Strict jail':'Open jail'}</b><span class="mut">${esc(r.shell||'')}</span>
      ${can&&r.enabled&&r.mechanism?`<div class="ov-row">${r.strict
        ?`<button class="endbtn" data-ov="strict" data-on="0" ${OVERSIGHT.busy?'disabled':''}>Let commands read the rest of the disk</button>`
        :`<button class="pact" data-ov="strict" data-on="1" ${OVERSIGHT.busy?'disabled':''}>${OVERSIGHT.busy==='strict'?'Switching…':'Make it strict'}</button>`}</div>`:''}</div></section>
    <div class="ov-reach">
      <div class="ov-rcol"><h3>${ovIc('ok')}Allowed</h3>${(r.allowed||[]).map(a=>`<div class="ov-rrow"><code>${esc(a.path)}</code>
        <span class="ov-tag">${a.mode==='rw'?'read and write':'read only'}</span><span class="mut">${esc(a.why||'')}</span></div>`).join('')}
        ${r.strict&&(r.system||[]).length?`<div class="ov-rrow"><code>${(r.system||[]).map(esc).join(' ')}</code><span class="ov-tag">read only</span><span class="mut">The system's programs and settings, for commands</span></div>`:''}</div>
      <div class="ov-rcol"><h3>${ovIc('bad')}Never shown to a command</h3>${(r.hidden||[]).map(a=>`<div class="ov-rrow"><code>${esc(a.path)}</code><span class="mut">${esc(a.why||'')}</span></div>`).join('')}
        ${r.strict?`<div class="ov-rrow"><code>everything else</code><span class="mut">Not there at all in a strict jail</span></div>`:''}</div></div>
    <p class="mut">File tools: ${esc(r.files||'')}</p>`;
  }
  return h;
}

/* ---- Findings ---- */
function ovFinding(f,d){
  const a=OVERSIGHT.ask,fo=f.owner||'',mine=ovMine(f);
  const holding=a&&a.t==='hold'&&a.f===f.id&&(a.o||'')===fo,acking=a&&a.t==='ack'&&a.f===f.id&&(a.o||'')===fo;
  const fix=f.fix||{},at=`data-f="${esc(f.id)}" data-o="${esc(fo)}"`;
  const subj=(d.principals||[]).find(r=>r.key===f.subject&&(r.owner||'')===fo);
  const about=subj?esc(subj.name)+' <span class="ov-tag">'+esc(subj.what||'')+'</span>'
    :(f.subject&&!/^(sys|alert):/.test(f.id)&&String(f.subject).includes(':'))?esc(f.subject):'';
  let fixBtn='',fixDoor='';
  if(fix.do==='hold')fixBtn=`<button class="pact ov-danger" data-ov="hold?" data-k="${esc(fix.kind+':'+fix.id)}" ${at}>Hold it…</button>`;
  else if(fix.do==='release')fixBtn=`<button class="pact" data-ov="release" data-q="${esc(fix.qid||'')}" data-o="${esc(fo)}" ${OVERSIGHT.busy?'disabled':''}>Release</button>`;
  else if(fix.do==='strict')fixBtn=`<button class="pact" data-ov="strict" data-on="1" ${OVERSIGHT.busy?'disabled':''}>Make it strict</button>`;
  else if(fix.do==='open'||fix.do==='revoke'){fixDoor=fix.door||f.door||'app:permissions';
    fixBtn=`<button class="pact" data-ov="go" data-d="${esc(fixDoor)}">Open ${esc(ovDoorName(fixDoor))}</button>`}
  const door=f.door&&f.door!==fixDoor?`<button class="endbtn" data-ov="go" data-d="${esc(f.door)}">Open ${esc(ovDoorName(f.door))}</button>`:'';
  return `<article class="ov-f ov-f-${OV_LEVEL[f.level]?f.level:'info'}${f.ack?' acked':''}">
    <header>${ovLevel(f.level)}<b class="grow">${esc(f.title||'')}</b>${f.owner_name&&d.scope==='everyone'?`<span class="ov-tag who">${esc(f.owner_name)}</span>`:''}</header>
    <p>${esc(f.words||'')}</p>
    ${about?`<div class="ov-meta">About ${about}</div>`:''}
    ${f.ack?`<div class="ov-meta">Acknowledged${f.ack.by?' by '+esc(f.ack.by):''}${f.ack.at?', '+esc(ovAgo(f.ack.at)):''}${f.ack.note?': '+esc(f.ack.note):''}</div>`:''}
    ${holding?ovHoldForm('hold'):acking?`<div class="ov-ask"><label class="ov-l">A note for whoever reads this next (optional)<input id="ov-reason" data-keep data-first data-enter="ack" maxlength="300" placeholder="Why this is fine"></label>
      <div class="ov-row"><button class="endbtn" data-ov="cancel">Cancel</button><button class="pact" data-ov="ack" ${OVERSIGHT.busy?'disabled':''}>Acknowledge</button></div></div>`
    :`<div class="ov-row">${fixBtn}${door}<span class="sp"></span>
      ${!mine?'':f.ack?`<button class="endbtn" data-ov="unack" ${at} ${OVERSIGHT.busy?'disabled':''}>Take back</button>`:`<button class="endbtn" data-ov="ack?" ${at}>Acknowledge…</button>`}</div>`}
  </article>`;
}
function ovFindings(d){
  const all=d.findings||[],open=all.filter(f=>!f.ack&&f.level!=='info'),rest=all.filter(f=>f.ack||f.level==='info');
  let h=`<h1 class="ov-title">Findings</h1>`;
  h+=open.length?open.map(f=>ovFinding(f,d)).join('')
    :`<div class="ov-empty">${ovIc('ok')}<span>Nothing needs you.</span></div>`;
  if(rest.length){
    const acked=rest.filter(f=>f.ack).length;
    h+=`<details class="ov-fold" ${OVERSIGHT.fold?'open':''}><summary data-ov="fold">${acked?ovN(acked,'acknowledged','acknowledged')+', ':''}${rest.length-acked} for your information</summary>
      ${rest.map(f=>ovFinding(f,d)).join('')}</details>`;
  }
  return h;
}

/* ---- Activity ----
   One measure (decisions a day) split three ways, so one axis and a stacked bar. Allowed is
   the quiet ink, asked is the accent, refused is the error colour with a hatch: the three
   stay apart without colour. The legend names them, each bar says its numbers on hover or
   focus, and the same numbers are a table for a screen reader. */
function ovTiles(label,t){
  t=t||{};
  return `<div class="ov-tiles" role="group" aria-label="${label}"><span class="ov-k">${label}</span>
    <div class="ov-tile"><b>${(t.allowed|0).toLocaleString()}</b><span>Allowed</span></div>
    <div class="ov-tile"><b>${(t.asked|0).toLocaleString()}</b><span>Asked you</span></div>
    <div class="ov-tile"><b>${(t.denied|0).toLocaleString()}</b><span>Refused</span></div>
    <div class="ov-tile"><b>${(t.changes|0).toLocaleString()}</b><span>Rule changes</span></div></div>`;
}
function ovChart(series){
  const tot=s=>(s.allowed|0)+(s.asked|0)+(s.denied|0);
  const peak=Math.max(0,...series.map(tot));
  if(!peak)return `<div class="ov-empty">${ovIc('activity')}<span>No decisions in the last ${series.length} days.</span></div>`;
  const step=Math.pow(10,Math.floor(Math.log10(peak))),top=Math.max(2,Math.ceil(peak/step)*step);
  const seg=(cls,n)=>n?`<i class="${cls}" style="flex:${n} 0 0"></i>`:'';
  const sum=series.reduce((a,s)=>({allowed:a.allowed+(s.allowed|0),asked:a.asked+(s.asked|0),denied:a.denied+(s.denied|0)}),{allowed:0,asked:0,denied:0});
  return `<figure class="ov-fig">
    <figcaption><b>Decisions a day</b><span class="mut">The last ${series.length} days.</span></figcaption>
    <div class="ov-legend" aria-hidden="true"><span><i class="al"></i>Allowed</span><span><i class="as"></i>Asked you</span><span><i class="rf"></i>Refused</span></div>
    <div class="ov-chart" role="img" aria-label="Decisions a day for ${series.length} days: ${sum.allowed} allowed, ${sum.asked} asked, ${sum.denied} refused. The busiest day had ${peak}.">
      <div class="ov-yax" aria-hidden="true"><span>${top.toLocaleString()}</span><span>${(top/2).toLocaleString()}</span><span>0</span></div>
      <div class="ov-plot">
        <div class="ov-bars">${series.map((s,i)=>{const n=tot(s),d=String(s.day||'').split(' ');
          return `<div class="ov-col" tabindex="0" data-tip="${esc(s.day||'')}: ${s.allowed|0} allowed, ${s.asked|0} asked, ${s.denied|0} refused">
            <div class="ov-stack" style="height:${n?Math.max(2,100*n/top).toFixed(2):0}%">${seg('rf',s.denied|0)}${seg('as',s.asked|0)}${seg('al',s.allowed|0)}</div>
            <span class="ov-xl${i%2?' odd':''}"><b>${esc(d[0]||'')}</b><small> ${esc(d[1]||'')}</small></span></div>`}).join('')}</div>
        <div class="ov-tip" hidden></div>
      </div>
    </div>
    <table class="ov-vh"><caption>Decisions a day</caption><thead><tr><th>Day</th><th>Allowed</th><th>Asked</th><th>Refused</th></tr></thead>
      <tbody>${series.map(s=>`<tr><td>${esc(s.day||'')}</td><td>${s.allowed|0}</td><td>${s.asked|0}</td><td>${s.denied|0}</td></tr>`).join('')}</tbody></table>
  </figure>`;
}
function ovActivity(d){
  const a=d.activity||{},top=a.top||[],ref=a.refused||[];
  const who=w=>{const key=String(w||'').includes(':')?w:w+':';
    const r=(d.principals||[]).find(x=>x.key===key&&ovMine(x));
    return r?esc(r.name)+' <span class="ov-tag">'+esc(r.what||'')+'</span>':esc(w||'')};
  const peak=Math.max(1,...top.map(t=>t.n|0));
  return `<h1 class="ov-title">What the gate decided</h1>
    ${ovTiles('Today',a.day)}${ovTiles('This week',a.week)}
    ${ovChart(a.series||[])}
    <div class="ov-two">
      <section><h2 class="ov-sec">Who asked the most <span class="mut">7 days</span></h2>
        ${top.length?`<div class="ov-list">${top.map(t=>`<div class="ov-rank"><div class="grow"><b>${who(t.who)}</b>
            <div class="ov-rbar"><i style="width:${Math.max(2,Math.round(100*(t.n|0)/peak))}%"></i></div></div>
          <span class="ov-num"><b>${(t.n|0).toLocaleString()}</b>${t.denied?`<small>${t.denied|0} refused</small>`:''}</span></div>`).join('')}</div>`
          :'<p class="mut">Nothing asked for anything this week.</p>'}</section>
      <section><h2 class="ov-sec">Most refused <span class="mut">7 days</span></h2>
        ${ref.length?`<div class="ov-list">${ref.map(r=>`<div class="ov-rank"><div class="grow"><b class="ov-mono">${esc(r.resource||'')}</b><span class="mut">${esc(r.action||'')}</span></div>
          <span class="ov-num"><b>${(r.n|0).toLocaleString()}</b></span></div>`).join('')}</div>`
          :'<p class="mut">Nothing was refused this week.</p>'}</section>
    </div>
    <div class="ov-row ov-doors"><button class="endbtn" data-ov="go" data-d="app:permissions:ledger">Open the Ledger</button>
      ${d.machine?`<a class="endbtn" href="/api/oversight/export?days=7" download>Export the record</a>${typeof pInfo==='function'?pInfo('Seven days of the ledger and the security record as JSON lines, for a log collector.'):''}`:''}</div>`;
}
function ovTip(e){
  const col=e.target&&e.target.closest&&e.target.closest('.ov-col');if(!col)return;
  const plot=col.closest('.ov-plot'),tip=plot&&plot.querySelector('.ov-tip');if(!tip)return;
  tip.textContent=col.dataset.tip||'';tip.hidden=false;
  const x=col.offsetLeft+col.offsetWidth/2,half=tip.offsetWidth/2;
  tip.style.left=Math.max(half,Math.min(plot.clientWidth-half,x))+'px';
}
function ovTipOff(e){
  const col=e.target&&e.target.closest&&e.target.closest('.ov-col');if(!col)return;
  const tip=col.closest('.ov-plot').querySelector('.ov-tip');if(tip)tip.hidden=true;
}

/* ---- Reports ---- */
var OV_DAYS=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
function ovSel(id,label,opts,cur){
  return `<label class="ov-l">${label}<select id="${id}" data-set>${opts.map(([v,l])=>`<option value="${esc(v)}" ${String(v)===String(cur)?'selected':''}>${esc(l)}</option>`).join('')}</select></label>`;
}
function ovChanges(rep){
  const ch=rep.changes||{};
  if(ch.first)return '<p class="mut">This is the first report kept, so there is nothing to compare it with.</p>';
  const nf=ch.new_findings||[],rs=ch.resolved||[],np=ch.new_principals||[],gp=ch.gone_principals||[],sy=ch.systems||[];
  if(!nf.length&&!rs.length&&!np.length&&!gp.length&&!sy.length)return `<p class="mut">Nothing changed since ${esc(ovWhen(ch.since))}.</p>`;
  const fl=(title,rows)=>rows.length?`<h3 class="ov-sub">${title} <span class="mut">${rows.length}</span></h3><div class="ov-list">${rows.map(f=>`<div class="ov-sys"><span class="ov-stc">${ovLevel(f.level)}</span><div class="grow"><b>${esc(f.title||'')}</b><span>${esc(f.words||'')}</span></div></div>`).join('')}</div>`:'';
  const pl=(title,rows)=>rows.length?`<h3 class="ov-sub">${title} <span class="mut">${rows.length}</span></h3><div class="ov-list">${rows.map(r=>`<div class="ov-sys"><span class="ov-stc"><span class="ov-tag">${esc(r.what||r.kind||'')}</span></span><div class="grow"><b>${esc(r.name||r.key||'')}</b><span>${esc(r.words||'')}</span></div></div>`).join('')}</div>`:'';
  return `<p class="mut">Since ${esc(ovWhen(ch.since))}.</p>`
    +fl('New findings',nf)+fl('Resolved',rs)+pl('New, and can act here',np)+pl('Gone',gp)
    +(sy.length?`<h3 class="ov-sub">Systems that changed <span class="mut">${sy.length}</span></h3><div class="ov-list">${sy.map(s=>`<div class="ov-sys"><div class="ov-was">${ovState(s.was)}<span aria-hidden="true">→</span><span class="ov-vh">became</span>${ovState(s.now)}</div><div class="grow"><b>${esc(s.name||'')}</b><span>${esc(s.line||'')}</span></div></div>`).join('')}</div>`:'');
}
function ovReportOpen(rep){
  const c=rep.counts||{};
  return `<section class="ov-card ov-rep">
    <header><div class="grow"><b>${esc(ovWhen(rep.at))}</b><span>${esc(rep.line||'')}</span></div>
      <button class="endbtn" data-ov="rep-close">Close</button></header>
    <div class="ov-counts small">${OV_LEVELS.filter(l=>c[l]|0).map(l=>`<span class="ov-count">${ovIc(l)}<b>${c[l]|0}</b><span>${OV_LEVEL[l]}</span></span>`).join('')}</div>
    <h2 class="ov-sec">What changed</h2>${ovChanges(rep)}
    <div class="ov-row"><a class="endbtn" href="/api/oversight/report/${encodeURIComponent(rep.name||'')}?format=md" download>Download (Markdown)</a></div>
  </section>`;
}
function ovReports(d){
  const s=d.settings||{},list=OVERSIGHT.reports,rep=OVERSIGHT.rep;
  const hours=[...Array(24).keys()].map(h=>[h,String(h).padStart(2,'0')+':00']);
  let h=`<h1 class="ov-title">Reports</h1>
    <section class="ov-card"><h2 class="ov-h">On a schedule</h2>
      <div class="ov-fields">
        ${ovSel('ov-s-report','Keep a report',[['off','Off'],['daily','Daily'],['weekly','Weekly']],s.report)}
        ${s.report==='off'?'':ovSel('ov-s-hour','At',hours,s.hour)}
        ${s.report==='weekly'?ovSel('ov-s-weekday','On',OV_DAYS.map((x,i)=>[i,x]),s.weekday):''}
        ${ovSel('ov-s-notify','Tell me about',[['off','Nothing'],['critical','Critical only'],['high','High and up'],['medium','Medium and up']],s.notify)}
      </div>
      <div class="ov-switch"><label class="psw"><input type="checkbox" id="ov-s-auto" data-set ${s.auto_hold?'checked':''} aria-labelledby="ov-s-auto-l"><i></i></label>
        <div class="grow"><b id="ov-s-auto-l">Hold whatever is refused 25 times in ten minutes</b>
          <span class="mut">It stays held until a person releases it.</span></div></div>
    </section>
    <div class="ov-row ov-keep"><div class="grow"><b>Kept reports</b><span class="mut">Each one says what changed since the one before.</span></div>
      <button class="pact" data-ov="keep-report" ${OVERSIGHT.busy?'disabled':''}>${OVERSIGHT.busy==='report'?'Keeping…':'Keep a report now'}</button></div>`;
  if(rep)h+=ovReportOpen(rep);
  if(!list)h+='<p class="mut">loading…</p>';
  else if(!list.length)h+=`<div class="ov-empty">${ovIc('reports')}<span>No report has been kept yet.</span></div>`;
  else h+=`<div class="ov-list">${list.map(r=>`<button class="ov-sys ov-replink${rep&&rep.name===r.name?' on':''}" data-ov="rep-open" data-n="${esc(r.name)}">
      <span class="ov-stc">${ovState(r.state==='attention'?'bad':r.state==='review'?'note':'ok')}</span>
      <div class="grow"><b>${esc(ovWhen(r.at))}</b><span>${esc(r.line||'')}</span></div>
      <span class="ov-delta">${r.new?`<b class="up">+${r.new|0} new</b>`:''}${r.resolved?`<b>${r.resolved|0} resolved</b>`:''}<small>${r.how==='scheduled'?'On schedule':'By hand'}</small></span></button>`).join('')}</div>`;
  return h;
}

/* ---- what a person pressed ---- */
function ovAskVal(){const el=(ovBody()||document).querySelector('#ov-reason');return el?el.value.trim():''}
async function ovClick(e){
  const b=e.target.closest&&e.target.closest('[data-ov]');if(!b||b.disabled)return;
  const act=b.dataset.ov,d=OVERSIGHT.d||{};
  if(act==='fold'){OVERSIGHT.fold=!b.parentNode.open;return}       /* the details toggles itself */
  if(act==='retry'||act==='refresh')return ovDo('check',async()=>{});
  if(act==='tab')return ovTab(b.dataset.t);
  if(act.startsWith('nw-'))return nwClick(b);
  if(act==='go'){if(!ovGo(b.dataset.d))toast('That place is not in this version of Bento.',{kind:'warn'});return}
  if(act==='cancel'){OVERSIGHT.ask=null;return ovPaint()}
  if(act==='kind'){OVERSIGHT.kind=b.dataset.kd||'';return ovPaint()}
  if(act==='scope'){OVERSIGHT.scope=b.dataset.s==='everyone'?'everyone':'mine';OVERSIGHT.ask=null;return ovDo('scope',async()=>{})}
  if(act==='pause?'){OVERSIGHT.ask={t:'pause',machine:false};OVERSIGHT._focus=true;return ovPaint()}
  if(act==='pause-scope'){if(OVERSIGHT.ask)OVERSIGHT.ask.machine=!!b.dataset.s;return ovPaint()}
  if(act==='pause'){
    const reason=ovAskVal(),machine=d.scope==='machine'||!!(OVERSIGHT.ask&&OVERSIGHT.ask.machine);
    return ovDo('pause',async()=>{const r=await ovApi('/api/oversight/pause','PUT',{on:true,machine,reason});
      OVERSIGHT.ask=null;ovPausedSet(r.paused||true);toast('Stopped. Agents are paused.',{kind:'ok'})})}
  if(act==='resume')return ovResume();
  if(act==='hold?'){OVERSIGHT.ask={t:'hold',k:b.dataset.k||'',o:b.dataset.o||'',f:b.dataset.f||''};OVERSIGHT._focus=true;return ovPaint()}
  if(act==='hold'){
    const a=OVERSIGHT.ask;if(!a||a.t!=='hold')return;
    const i=a.k.indexOf(':'),body={kind:a.k.slice(0,i),id:a.k.slice(i+1),reason:ovAskVal()};
    if(a.o)body.owner=a.o;
    return ovDo('hold',async()=>{await ovApi('/api/oversight/hold','POST',body);OVERSIGHT.ask=null;toast('Stopped. It is held until you release it.',{kind:'ok'})})}
  if(act==='release'){
    const body={qid:b.dataset.q||''};if(b.dataset.o)body.owner=b.dataset.o;
    return ovDo('release',async()=>{await ovApi('/api/oversight/release','POST',body);toast('Released. It can run again.',{kind:'ok'})})}
  if(act==='ack?'){OVERSIGHT.ask={t:'ack',f:b.dataset.f||'',o:b.dataset.o||''};OVERSIGHT._focus=true;return ovPaint()}
  if(act==='ack'){
    const a=OVERSIGHT.ask;if(!a||a.t!=='ack')return;
    const note=ovAskVal();
    return ovDo('ack',async()=>{await ovApi('/api/oversight/ack','POST',{id:a.f,note,on:true});OVERSIGHT.ask=null;OVERSIGHT.fold=true})}
  if(act==='unack')return ovDo('ack',async()=>{await ovApi('/api/oversight/ack','POST',{id:b.dataset.f||'',note:'',on:false})});
  if(act==='keep-report')return ovDo('report',async()=>{
    const r=await ovApi('/api/oversight/report','POST',OVERSIGHT.scope==='everyone'?{scope:'everyone'}:{});
    OVERSIGHT.rep=r.report||null;await ovReportsLoad();OVERSIGHT._show=true;toast('Saved the report.',{kind:'ok'})});
  if(act==='strict'){
    const on=b.dataset.on==='1';
    return ovDo('strict',async()=>{await ovApi('/api/oversight/strict','PUT',{on});
      toast(on?'Strict. Commands see only their folders and the system\u2019s programs.':'Open. Commands can read the disk outside the homes again.',{kind:'ok'})})}
  if(act==='door'){
    /* One of Bento's own doors to this computer only, or back (exposure.fix_for). The page's own port
       restarts the server; the page comes back by itself. */
    const kind=b.dataset.k||'',to=b.dataset.to||'',port=(((d.exposure||{}).ports||{}).ports||[]).find(p=>p.fix&&p.fix.kind===kind);
    const words=(port&&port.fix&&port.fix.words)||'';
    if(!await osConfirm(b.textContent.trim()+'?',words,{confirmText:b.textContent.trim()}))return;
    return ovDo('door:'+kind,async()=>{const r=await ovApi('/api/oversight/exposure','PUT',{kind,to});
      toast((r.said?r.said[0].toUpperCase()+r.said.slice(1):'Done')+(r.restarting?'. Restarting…':'.'),{kind:'ok'})})}
  if(act==='rep-close'){OVERSIGHT.rep=null;return ovPaint()}
  if(act==='rep-open'){
    const name=b.dataset.n||'';
    try{const r=await ovApi('/api/oversight/report/'+encodeURIComponent(name));OVERSIGHT.rep={...r,name};OVERSIGHT._show=true;ovPaint()}
    catch(err){toast(err.message||String(err),{kind:'err'})}
    return}
}
function ovInput(e){
  if(e.target.id!=='ov-q')return;
  OVERSIGHT.q=e.target.value;ovPaint();
}
function ovKey(e){
  if(e.key!=='Enter'||!e.target.dataset||!e.target.dataset.enter)return;
  const b=(ovBody()||document).querySelector(`[data-ov="${e.target.dataset.enter}"]`);if(b){e.preventDefault();b.click()}
}
async function ovChange(e){                 /* the schedule saves itself */
  if(!e.target.dataset||!('set' in e.target.dataset))return;
  const body=ovBody(),v=id=>{const el=body.querySelector('#'+id);return el?el.value:undefined};
  const cur=(OVERSIGHT.d||{}).settings||{},patch={report:v('ov-s-report'),notify:v('ov-s-notify'),auto_hold:!!(body.querySelector('#ov-s-auto')||{}).checked};
  patch.hour=v('ov-s-hour')===undefined?cur.hour:+v('ov-s-hour');
  patch.weekday=v('ov-s-weekday')===undefined?cur.weekday:+v('ov-s-weekday');
  try{const r=await ovApi('/api/oversight/settings','PUT',patch);
    if(OVERSIGHT.d)OVERSIGHT.d.settings=r.settings||patch;
    toast((r.dropped||[]).length?'Saved, but not '+r.dropped.join(', ')+'.':'Saved.',{kind:(r.dropped||[]).length?'warn':'ok',ms:1800})}
  catch(err){toast(err.message||String(err),{kind:'err'})}
  ovPaint();
}
