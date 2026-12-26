/* ================= Oversight: how things stand, and what needs you =================
   The page of agentos/oversight.py. One answer (/api/oversight) drawn as six pages:
   Overview (how it stands in a sentence, what needs you as things to act on, and one calm line for
   each group of systems), Who can do what (everything that can act here, each one stoppable),
   Exposure (ports, the firewall, the folders agents reach), Connections (27d-netwatch.js),
   Activity (what was decided lately) and Reports (the schedule, and what changed between two).

   Nothing here decides anything. The rules are the server's, the numbers are read from records it
   already keeps, and the two stops (hold one thing, pause every agent) are routes a person presses.
   A fix that takes rules back has no route of its own, so it is a door into Permissions.

   GUI: this. TUI: `bento oversight` (the same snapshot, with the server down). SUI: this page. A Zero
   has no Oversight: its hub is where its access is decided (ZERO_APPS in 00k-zeroface.js leaves it out).

   Every name, line and reason is somebody's words (an app's publisher, a linked team, another
   machine), so all of it is the kit's text nodes. The pause and the pill on the desktop that says it:
   27ca-pausepill.js. State is `var`: 09-websocket.js calls oversightPulse() and loads first. */
var OVERSIGHT={tab:'overview',d:null,scope:'mine',q:'',kind:'',busy:'',reports:null,rep:null,paused:null,told:{},err:'',seq:0};
var OV_TABS=[['overview','Overview'],['access','Who can do what'],['exposure','Exposure'],['connections','Connections'],['activity','Activity'],['reports','Reports']];

/* never colour alone: every state and every level is a word too */
var OV_STATE={ok:'OK',note:'Worth knowing',warn:'Warning',bad:'Problem',off:'Off',unknown:'Unknown'};
var OV_LEVEL={critical:'Critical',high:'High',medium:'Medium',low:'Low',info:'Info'};
function ovState(s){const k=OV_STATE[s]?s:'unknown';return kChip(OV_STATE[k],{ok:'ok',warn:'warn',bad:'err'}[k])}
function ovLevel(l){const k=OV_LEVEL[l]?l:'info';return kChip(OV_LEVEL[k],{critical:'err',high:'warn',medium:'warn'}[k])}

/* ---- doors: one function, and three tables a test reads ----
   A door is "app:<id>", "app:permissions:<tab>", "settings:<tab>" or "settings:<tab>:<section>".
   oversight.py names tabs by the word on screen; these tables turn each into the id the page
   uses, so a door that names nothing real goes nowhere and says so. */
var OV_APPS={mcp:'mcp',mission:'jobs',permissions:'permissions',users:'users'};
var OV_PERM_TABS={ledger:'ledger',quarantine:'quarantine'};
var OV_SETTINGS={providers:'ai',agents:'agent',channels:'channels',network:'network',permissions:'permissions',system:'system',accounts:'accounts',executors:'executors'};
var OV_SUBS={'permissions:Security':'Security','system:Backup':'Backup & cloud','system:Encryption':'Encryption'};
/* a door whose thing lives in another app */
var OV_ELSEWHERE={'system:Remote access':()=>{
  if(typeof SYS!=='undefined'&&typeof SYS_TABS!=='undefined')SYS.tab=Math.max(0,SYS_TABS.indexOf('Remote access'));
  const had=typeof winsOf==='function'&&winsOf('syssettings').length;
  openApp('syssettings');if(had)refreshApp('syssettings')}};
var OV_NAMES={'oversight:connections':'Connections','app:mcp':'Connectors','app:mission':'Missions','app:permissions':'Permissions','app:permissions:ledger':'What happened',
  'app:permissions:quarantine':'Quarantine','oversight:exposure':'Exposure','app:users':'Users','settings:system:Remote access':'Remote access','oversight:pause':'the pause',
  'settings:providers':'AI providers','settings:agents':'Agents','settings:executors':'Executors','settings:channels':'Channels','settings:network':'Network','settings:accounts':'Accounts','settings:system':'System','settings:permissions':'Permission settings',
  'settings:permissions:Security':'Security','settings:system:Backup':'Backup','settings:system:Encryption':'Encryption'};
function ovDoorName(door){return OV_NAMES[door]||(String(door||'').startsWith('settings:')?'Settings':'it')}
function ovGo(door){
  const p=String(door||'').split(':'),k=p[0],a=p[1]||'',b=p.slice(2).join(':');
  if(k==='oversight'&&a==='exposure'){OVERSIGHT.tab='exposure';openApp('oversight');ovPaint();return true}
  if(k==='oversight'&&a==='connections'){OVERSIGHT.tab='connections';openApp('oversight');ovPaint();return true}
  if(k==='oversight'){OVERSIGHT.tab='overview';openApp('oversight');ovPaint();if(a==='pause'&&!OVERSIGHT.paused)setTimeout(ovPauseAsk,300);return true}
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
async function ovDo(label,fn){          /* one action at a time, and a failure is a sentence. True when it worked */
  if(OVERSIGHT.busy)return false;
  let ok=true;OVERSIGHT.busy=label;ovPaint();
  try{await fn()}catch(e){ok=false;toast(e.message||String(e),{kind:'err'})}
  OVERSIGHT.busy='';await ovLoad();return ok;
}
/* one decision that takes a line of why: a sheet that stays, words and all, until it worked */
function ovSheet(o){
  const why=o.field?kInput({placeholder:o.field[1],max:300,label:o.field[0],enter:()=>go.click()}):null;
  const go=kBtn(o.go,async()=>{go.disabled=true;const v=why?why.value.trim():'';if(await ovDo(o.busy,()=>o.do(v)))sh.close();else go.disabled=false},{kind:o.danger?'danger':'primary'});
  const sh=kSheet({title:o.title,actions:[kBtn('Cancel',()=>sh.close()),go]},o.words?kText(o.words):null,o.body||null,why?kField(o.field[0],why):null);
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
  return (d.working|0)+' working'+(look?', '+look+' to look at':'')+(off?', '+off+' switched off':'')+'.';
}
/* "A, B and C" */
function ovAnd(l){return l.length<2?l.join(''):l.slice(0,-1).join(', ')+' and '+l[l.length-1]}
/* the first sentence, and the rest of it */
function ovSplit(t){const m=/^(.*?[.!?])\s+(\S[^]*)$/.exec(String(t||''));return m?[m[1],m[2]]:[String(t||''),'']}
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
      {kind:urgent?'warn':'info',ms:9000,label:'Review',go:()=>{OVERSIGHT.tab='overview';openApp('oversight');ovPaint()}});
  }
  if(ev.report)OVERSIGHT.reports=null;
  if(!ovBody())return;
  clearTimeout(OVERSIGHT._t);OVERSIGHT._t=setTimeout(ovLoad,250);
}

/* ---- the window ---- */
async function renderOversight(body,w){
  stopWinTicks(w);
  if(!body.querySelector('[data-oversight]'))body.replaceChildren(kRoot(kPage({},kText('Checking how things stand…'))));
  await ovLoad();
  /* once a minute while the window can be seen; winTick sleeps it otherwise */
  winTick(w,ovLoad,60000,{now:false,key:'poll'});
}
async function ovLoad(){
  const body=ovBody();if(!body)return;
  const seq=++OVERSIGHT.seq;
  try{
    /* what each tool does in words, and the apps' own icons (Permissions reads the same) */
    if(!PERM.opts.words)PERM.opts=await ovApi('/api/policy/options').catch(()=>PERM.opts);
    if(!PERM.apps.length)PERM.apps=(await ovApi('/api/apps').catch(()=>({}))).apps||[];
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
  }
  if(OVERSIGHT.tab==='reports'&&!OVERSIGHT.reports)await ovReportsLoad();
  ovPaint();
}
async function ovReportsLoad(){
  try{OVERSIGHT.reports=(await ovApi('/api/oversight/reports')).reports||[]}
  catch(e){OVERSIGHT.reports=OVERSIGHT.reports||[];toast(e.message||String(e),{kind:'err'})}
}
async function ovTab(t){
  OVERSIGHT.tab=t;OVERSIGHT.rep=null;ovPaint();
  if(t==='reports'){await ovReportsLoad();ovPaint()}
}
function ovPaint(){
  const body=ovBody(),d=OVERSIGHT.d;if(!body)return;
  if(!d){if(OVERSIGHT.err)body.replaceChildren(kRoot(kPage({},kEmpty({icon:'shield',title:'Oversight couldn’t be read',body:OVERSIGHT.err,action:kBtn('Try again',()=>ovDo('check',async()=>{}))}))));return}
  if(OVERSIGHT.tab==='findings'||!OV_TABS.some(t=>t[0]===OVERSIGHT.tab))OVERSIGHT.tab='overview';   /* what was found is on the first page */
  const at=OVERSIGHT.tab+(OVERSIGHT.rep?':'+OVERSIGHT.rep.name:''),old=body.querySelector('[data-oversight]'),same=old&&old.dataset.oversight===at,keep=same?kKeep(body):null,top=same?old.scrollTop:0;
  const c=d.counts||{},open=(c.critical|0)+(c.high|0)+(c.medium|0)+(c.low|0),n={overview:open,connections:(d.connections||{}).waiting|0};
  const page=({overview:ovOverview,access:ovAccess,exposure:ovExposure,connections:ovConnections,activity:ovActivity,reports:ovReports})[OVERSIGHT.tab](d);
  const r=kRoot(kPage({},kTabs(OV_TABS.map(([id,label])=>({id,label,n:n[id]||null})),OVERSIGHT.tab,ovTab),
    OVERSIGHT.err?kNote('Could not check again. '+OVERSIGHT.err,'warn'):null,OVERSIGHT.tab==='overview'?null:ovPausedAsk(d),page));
  r.dataset.oversight=at;body.replaceChildren(r);r.scrollTop=top;if(keep)keep(body);
}
function ovBtn(label,on,o){return kBtn(label,on,{...(o||{}),disabled:!!OVERSIGHT.busy})}
function ovDoor(door,label){return kBtn(label||'Open '+ovDoorName(door),()=>{if(!ovGo(door))toast('That place is not in this version of Bento.',{kind:'warn'})},{size:'sm'})}
/* whose agents: only where an admin may look at every account */
function ovScope(d){
  return d.can_everyone?kSeg([{value:'mine',label:'Mine'},{value:'everyone',label:'Every account'}],d.scope==='everyone'?'everyone':'mine',v=>{OVERSIGHT.scope=v;ovDo('scope',async()=>{})}):null;
}

/* ---- paused: the title of the first page, and said at the top of every other one ---- */
function ovPausedWords(d){
  const p=d.paused,machine=p.scope==='machine',may=!machine||d.can_machine;
  return {may,title:machine&&d.scope!=='machine'?'Every account’s agents are paused.':machine?'Every agent on this machine is paused.':'Your agents are paused.',
    sub:'Paused'+(p.by?' by '+p.by:'')+(p.at?(p.by?', ':' ')+ovAgo(p.at):'')+'.'+(p.reason?' Reason: '+p.reason+'.':'')+' Nothing runs until somebody resumes them.'+(may?'':' An admin can do that.')};
}
function ovResumeBtn(){return ovBtn(OVERSIGHT.busy==='resume'?'Resuming…':'Resume',()=>ovResume(),{kind:'primary'})}
function ovPausedAsk(d){if(!d.paused)return null;const w=ovPausedWords(d);return kAsk({title:w.title,sub:w.sub},[w.may?ovResumeBtn():null])}

/* ---- Overview ---- */
var OV_GROUPS=[['Protection','Protection','shield'],['Data','Your data','lock'],['Doors','Ways in','globe'],['Services','Services','sliders']];
function ovOverview(d){
  const sys=d.systems||[],all=d.findings||[],p=d.paused&&ovPausedWords(d),[line,more]=ovSplit(d.line);
  const now=all.filter(f=>!f.ack&&(f.level==='critical'||f.level==='high')),later=all.filter(f=>!f.ack&&(f.level==='medium'||f.level==='low')),
    know=all.filter(f=>!f.ack&&!now.includes(f)&&!later.includes(f)&&!(p&&f.door==='oversight:pause')),acked=all.filter(f=>f.ack);
  const pause=p||d.paused?null:ovBtn(d.scope!=='machine'&&!d.can_machine?'Pause my agents':'Pause every agent',()=>ovPauseAsk(),{title:'They stop at their next step, and stay stopped until you resume them'});
  return [kHead({title:p?p.title:line,sub:p?p.sub:(more?more+' ':'')+ovWorkingLine(d,sys)+' Checked '+ovAgo(d.at)+'.',
      actions:p?[p.may?ovResumeBtn():null].filter(Boolean):[pause,ovBtn('Check again',()=>ovDo('check',async()=>{}),{kind:'quiet',icon:'refresh'})]}),
    ovScope(d),p?kText(d.line):null,
    now.length?kStack(now.map(f=>ovFinding(f,d,true))):null,
    later.length?kSec({title:'Worth a look',sub:'When you have a moment.'},kList(later.map(f=>ovFinding(f,d)))):null,
    know.length?kSec({title:'Good to know'},kList(know.map(f=>ovFinding(f,d)))):null,
    kSec({title:'Everything Bento watches',sub:'Press one to read each part.'},kList(OV_GROUPS.map(([g,label,icon])=>ovGroup(label,icon,sys.filter(s=>s.group===g))).filter(Boolean))),
    acked.length?kFold(kCount(acked.length,'thing you said is fine','things you said are fine'),{},kList(acked.map(f=>ovFinding(f,d)))):null];
}
/* one calm line for a group: what needs a look by name first, then what is fine */
function ovGroup(label,icon,rows){
  if(!rows.length)return null;
  const by=st=>rows.filter(s=>st.includes(s.state)).map(s=>s.name),look=by(['warn','bad','unknown']),fine=by(['ok']),note=by(['note']),off=by(['off']);
  const say=[look.length?ovAnd(look)+(look.length===1?' needs a look.':' need a look.'):'',fine.length?ovAnd(fine)+(fine.length===1?' is fine.':' are fine.'):'',note.length?'Worth knowing: '+ovAnd(note)+'.':'',off.length?'Off: '+ovAnd(off)+'.':''].filter(Boolean);
  return kRow({lead:kMark(icon,null,'sm'),title:label,sub:say.join(' '),meta:[look.length?kChip('Needs a look','warn'):kChip('Fine','ok')],on:()=>{
    const sh=kSheet({title:label},kStack([...rows].sort((x,y)=>look.includes(y.name)-look.includes(x.name)).map(s=>kCard({sunk:true,title:s.name,sub:s.line||'',side:ovState(s.state)},s.door&&s.door!=='oversight:pause'?kBar({},(b=>{const go=b.onclick;b.onclick=()=>{sh.close();go()};return b})(ovDoor(s.door))):null))));
  }});
}
function ovPauseAsk(){
  const d=OVERSIGHT.d||{};if(d.paused)return;
  const accounts=d.scope!=='machine';            /* a machine with no accounts has one pause */
  let machine=!accounts;
  const body=kStack(),draw=()=>body.replaceChildren(...(accounts&&d.can_machine?[kSeg([{value:'',label:'My agents'},{value:'1',label:'Every account'}],machine?'1':'',v=>{machine=!!v;draw()})]:[]));
  draw();
  ovSheet({title:accounts&&!d.can_machine?'Pause my agents?':'Pause every agent?',words:'Chats, missions and schedules stop at their next step. Nothing is lost.',body,field:['Why (optional)','So the others know'],go:'Pause them',danger:true,busy:'pause',
    do:async reason=>{const r=await ovApi('/api/oversight/pause','PUT',{on:true,machine,reason});ovPausedSet(r.paused||true);toast('Stopped. Agents are paused.',{kind:'ok'})}});
}
function ovHoldAsk(key,name,owner){
  const i=key.indexOf(':'),body={kind:key.slice(0,i),id:key.slice(i+1)};if(owner)body.owner=owner;
  ovSheet({title:'Hold '+name+'?',words:'Nothing it asks for runs until you release it.',field:['Why are you holding it? (optional)','Shown wherever it is refused'],go:'Hold it',danger:true,busy:'hold',
    do:async reason=>{await ovApi('/api/oversight/hold','POST',{...body,reason});toast('Stopped. It is held until you release it.',{kind:'ok'})}});
}
function ovRelease(qid,owner){
  const body={qid};if(owner)body.owner=owner;
  return ovDo('release',async()=>{await ovApi('/api/oversight/release','POST',body);toast('Released. It can run again.',{kind:'ok'})});
}
function ovStrict(on){
  return ovDo('strict',async()=>{await ovApi('/api/oversight/strict','PUT',{on});
    toast(on?'Strict. Commands see only their folders and the system’s programs.':'Open. Commands can read the disk outside the homes again.',{kind:'ok'})});
}

/* one thing the rules found: what it is, the one thing to do about it, and "it's fine". One that needs you
   now is a thing to act on; the others are rows. A system's own finding says its first sentence, because
   its name ("Sandbox") says nothing about what is wrong. */
function ovFinding(f,d,big){
  const fo=f.owner||'',fix=f.fix||{},sys=/^sys:/.test(f.id),[one,rest]=sys?ovSplit(f.words):[f.title||'',f.words||''];
  const subj=(d.principals||[]).find(r=>r.key===f.subject&&(r.owner||'')===fo),o={size:'sm'};
  let act=null,at='';
  if(fix.do==='hold')act=ovBtn('Hold it',()=>ovHoldAsk(fix.kind+':'+fix.id,subj?subj.name:String(fix.id||'it'),fo),{...o,kind:'danger'});
  else if(fix.do==='release')act=ovBtn('Release it',()=>ovRelease(fix.qid||'',fo),o);
  else if(fix.do==='strict')act=ovBtn('Make it strict',()=>ovStrict(true),o);
  else if(fix.do==='open'||fix.do==='revoke'){at=fix.door||f.door||'app:permissions';act=ovDoor(at)}
  const door=f.door&&f.door!==at?ovDoor(f.door):null;
  const fine=!ovMine(f)||f.level==='info'&&!f.ack?null:f.ack?ovBtn('Bring it back',()=>ovDo('ack',()=>ovApi('/api/oversight/ack','POST',{id:f.id,note:'',on:false})),o)
    :ovBtn('It’s fine',()=>ovAckAsk(f,one),{...o,kind:'quiet',title:'It stops counting and stays listed at the end'});
  const about=[rest,f.owner_name&&d.scope==='everyone'?'On '+f.owner_name+'’s account.':'',subj&&!String(one+rest).includes(subj.name)?'About '+subj.name+'.':'',
    f.ack?'You said it’s fine'.replace('You',f.ack.by&&f.ack.by!=='you'?f.ack.by:'You')+(f.ack.at?', '+ovAgo(f.ack.at):'')+(f.ack.note?': '+f.ack.note:'')+'.':''].filter(Boolean).join(' ');
  const kids=[ovLevel(f.level),act,door,fine].filter(Boolean);
  const r=big?kAsk({title:one,sub:about,tall:true},kids):kRow({title:one,sub:about,meta:kids});
  r.dataset.finding=f.id;return r;
}
function ovAckAsk(f,title){
  ovSheet({title:'Leave this as it is?',words:title+' It stops counting, and stays listed at the end of the page.',field:['A note for whoever reads this next (optional)','Why this is fine'],go:'It’s fine',busy:'ack',
    do:note=>ovApi('/api/oversight/ack','POST',{id:f.id,note,on:true})});
}

/* ---- Who can do what ---- */
var OV_KINDS=[['user','Your agent'],['subagent','Specialists'],['app','Apps'],['flow','Missions'],['team','Linked teams and devices'],
  ['peer','Shared keys'],['client','Connected AI apps'],['pool','Community'],['chat','Phone chats'],['hook','Webhooks'],['account','Accounts']];
var OV_EXPO={secret:'Secret',site:'Website',folder:'Folder',program:'Program',service:'Service'};
/* what it can do, with each tool as an approval card says it */
function ovCan(r){
  const t=r.tools||[];if(!t.length||!/^Can /.test(r.words||''))return r.words||'';
  // a tool nobody has written a phrase for is named, after the ones that say what they do
  const named=x=>pmTool(x).startsWith('use the tool'),does=[...new Set(t.filter(x=>!named(x)).map(pmTool))],use=t.filter(named).map(x=>x.replace(/_/g,' '));
  const say=[...does.slice(0,3),...(does.length>3?['do '+kCount(does.length-3,'other thing','other things')]:[]),...(use.length?['use '+ovAnd(use.length>3?[...use.slice(0,2),(use.length-2)+' more']:use)]:[])];
  return 'Can '+ovAnd(say)+'.';
}
function ovReach(x){const f=x.family==='other'?'other things':x.family;return x.wide?f+': anything':f+': '+[x.allow?kCount(x.allow|0,'rule','rules')+' to allow':'',x.deny?(x.deny|0)+' to refuse':''].filter(Boolean).join(', ')}
function ovAccess(d){
  const every=d.scope==='everyone',q=OVERSIGHT.q.trim().toLowerCase(),all=d.principals||[];
  const hit=r=>!q||[r.name,r.what,r.words,ovCan(r),r.owner_name,r.id].concat(r.tools||[]).some(x=>String(x||'').toLowerCase().includes(q));
  const groups=OV_KINDS.map(([k,l])=>[k,l,all.filter(r=>r.kind===k)]).filter(g=>g[2].length),other=all.filter(r=>!OV_KINDS.some(k=>k[0]===r.kind));
  if(other.length)groups.push(['other','Other',other]);
  if(OVERSIGHT.kind&&!groups.some(g=>g[0]===OVERSIGHT.kind))OVERSIGHT.kind='';
  const held=all.filter(r=>r.held).length,rest=all.length-1,find=kSearch('Find a name, a tool or an account',OVERSIGHT.q,v=>{OVERSIGHT.q=v;clearTimeout(OVERSIGHT._q);OVERSIGHT._q=setTimeout(ovPaint,160)});
  const out=[kHead({title:every?kCount(all.length,'thing','things')+' can act here'+(held?', '+held+' held.':'.'):rest>0?agentName()+' and '+(rest===1?'one other':rest+' others')+' can act here'+(held?', '+held+' held.':'.'):'Only '+agentName()+' can act here.',
      sub:'Press one to read what it may do, or to stop it.'}),
    kBar({},find,groups.length>2?kSelect([{value:'',label:'Everybody ('+all.length+')'},...groups.map(([k,l,rows])=>({value:k,label:l+' ('+rows.length+')'}))],OVERSIGHT.kind,v=>{OVERSIGHT.kind=v;ovPaint()}):null,ovScope(d))];
  let shown=0;
  groups.forEach(([k,l,rows])=>{
    if(OVERSIGHT.kind&&OVERSIGHT.kind!==k)return;
    rows=rows.filter(hit);if(!rows.length)return;shown+=rows.length;
    out.push(kSec({title:l},kList(rows.map(r=>{const x=kRow({lead:pmFace(r.kind,r.id),title:r.name||r.id||r.kind,sub:ovCan(r)+(every&&r.owner_name?' '+r.owner_name+'’s.':''),
      meta:[r.held?kChip('Held','err'):null,r.last?'Used '+ovAgo(r.last):null].filter(Boolean),on:()=>ovWho(r,every)});x.dataset.who=r.key;return x}))));
  });
  if(!shown)out.push(kEmpty({icon:'search',title:'Nothing matches that',body:'Try another name, or clear what you typed.'}));
  const ex=(d.exposures||[]).filter(e=>!q||[e.name,e.words,e.owner_name].some(x=>String(x||'').toLowerCase().includes(q)));
  out.push(kSec({title:'Works with nobody there',sub:ex.length?'These keep working while you’re away.':'No secret, signed-in site, shared folder or tool server keeps working on its own.'},
    ex.length?kList(ex.map(e=>kRow({title:e.name||'',sub:(e.words||'')+(every&&e.owner_name?' '+e.owner_name+'’s.':''),meta:[OV_EXPO[e.kind]||e.kind||'',e.door?ovDoor(e.door,'Open'):null].filter(Boolean)}))):null));
  return out;
}
/* everything there is to know about one of them, and the way to stop it */
function ovWho(r,every){
  const used=[r.last?'Last used '+ovAgo(r.last)+'.':'Not used in 30 days.'];
  if(r.n7)used.push(ovN(r.n7,'decision')+' in 7 days'+(r.denied7?', '+(r.denied7|0)+' refused':'')+'.');
  if(r.in_missions)used.push(r.kind==='flow'?'It holds '+ovN(r.in_missions,'permission')+' while it’s on.':ovN(r.in_missions,'more permission')+' inside missions.');
  if(r.granted_at)used.push('First allowed '+ovAgo(r.granted_at)+'.');
  if(r.hands&&r.hands!=='default')used.push('Its hands: '+r.hands+'.');
  if(r.autonomy)used.push('How much it asks: '+r.autonomy+'.');
  if(every&&r.owner_name)used.push('On '+r.owner_name+'’s account.');
  const close=fn=>()=>{sh.close();fn()},acts=[r.held?kBtn('Release it',close(()=>ovRelease(r.held.id,r.owner||'')),{kind:'primary'}):r.holdable?kBtn('Hold it',close(()=>ovHoldAsk(r.key,r.name||r.id,r.owner||'')),{kind:'danger'}):null,
    r.door?kBtn('Open '+ovDoorName(r.door),close(()=>{if(!ovGo(r.door))toast('That place is not in this version of Bento.',{kind:'warn'})})):null].filter(Boolean);
  const sh=kSheet({title:r.name||r.id||r.kind,sub:r.what||'',actions:acts},
    r.held?kNote('Held '+ovAgo(r.held.at)+(r.held.reason?': '+r.held.reason:'')+'. Nothing it asks for runs until it is released.','err'):null,
    kText(ovCan(r)),(r.reach||[]).length?kLines(r.reach.map(x=>{const t=ovReach(x);return t.charAt(0).toUpperCase()+t.slice(1)+'.'})):null,kText(used.join(' ')),
    (r.tools||[]).length?kFold('The tools it can change things with ('+r.tools.length+')',{},kCode(r.tools.join('\n'))):null);
}

/* ---- Exposure: what the network sees, and what agents reach on the disk ----
   Every row is measured on the server (exposure.py): the sockets this process holds, whether a
   firewall is on, and the folders the jail and the file tools allow. Ports and the firewall are
   the machine's, so an admin's; everybody sees their own folders. */
function ovExposure(d){
  const x=d.exposure||{},r=x.reach,ports=x.ports,fw=x.firewall,rows=(ports&&ports.ports)||[],net=rows.filter(p=>p.scope==='network'),can=d.machine||d.can_machine;
  const known=ports&&ports.known,out=[kHead({title:known?net.length?kCount(net.length,'port is','ports are')+' open to your network.':'Nothing here can be reached from another machine.':r?r.strict?'Agents see their own folders, and nothing else.':'Agents keep to the folders you allow.':'What can be reached here.',
    sub:known?net.length?'Anything another machine sends still has to get past the sign-in.':'Only this computer can open Bento.':ports?ports.why||'The ports aren’t known here.':'The folders your agents may read and change.'})];
  if(known&&rows.length)out.push(kSec({title:'What the network sees'},kList(rows.map(p=>kRow({title:p.name||'',
    sub:String(p.proto).toUpperCase()+' '+(p.port|0)+(p.scope==='network'?', '+(p.addr==='0.0.0.0'||p.addr==='::'?'on every network this computer is on':'on '+p.addr):''),
    meta:[p.scope==='network'?kChip('Other machines','warn'):kChip('This computer','ok'),p.fix?ovBtn(OVERSIGHT.busy==='door:'+p.fix.kind?'Changing…':p.fix.label,()=>ovDoorMove(p.fix),{size:'sm',title:p.fix.words||''}):null].filter(Boolean)})))));
  if(fw)out.push(kSec({title:'Firewall'},kCard({title:{on:'It’s on',off:'It’s off'}[fw.state]||'Not known',sub:fw.kind||'',side:ovState({on:'ok',off:'warn',unknown:'unknown'}[fw.state]),body:fw.words||''},
    (x.commands||[]).length?kFold('How to switch it on',{open:fw.state==='off'},kText('Run these in a terminal on this computer. Bento doesn’t do it for you, because a wrong rule can lock you out of SSH.'),kCode((x.commands||[]).join('\n'))):null)));
  if(r){
    const path=a=>kRow({title:a.path,sub:a.why||'',meta:a.mode?[a.mode==='rw'?'Read and write':'Read only']:[]});
    out.push(kSec({title:'What agents reach on this disk'},
      kCard({title:!r.enabled?'No jail, it’s switched off':!r.mechanism?'Commands run with no jail':r.strict?'Strict jail':'Open jail',body:r.shell||'',side:r.strict?kChip('Strict','ok'):null},can&&r.enabled&&r.mechanism?kBar({},r.strict?ovBtn('Let commands read the rest of the disk',()=>ovStrict(false)):ovBtn(OVERSIGHT.busy==='strict'?'Switching…':'Make it strict',()=>ovStrict(true),{kind:'primary'})):null),
      (r.allowed||[]).length?kList([...(r.allowed||[]).map(path),...(r.strict&&(r.system||[]).length?[path({path:(r.system||[]).join(' '),mode:'ro',why:'The system’s programs and settings, for commands'})]:[])]):null,
      kText('File tools: '+(r.files||'')),
      kFold('Never shown to a command',{},kList([...(r.hidden||[]).map(path),...(r.strict?[path({path:'Everything else',why:'Not there at all in a strict jail'})]:[])]))));
  }
  return out;
}
/* One of Bento's own doors to this computer only, or back (exposure.fix_for). The page's own port
   restarts the server; the page comes back by itself. */
async function ovDoorMove(fix){
  if(!await osConfirm(fix.label+'?',fix.words||'',{confirmText:fix.label}))return;
  return ovDo('door:'+fix.kind,async()=>{const r=await ovApi('/api/oversight/exposure','PUT',{kind:fix.kind,to:fix.to});
    toast((r.said?r.said[0].toUpperCase()+r.said.slice(1):'Done')+(r.restarting?'. Restarting…':'.'),{kind:'ok'})});
}

/* ---- Activity: one measure (decisions a day) split three ways ---- */
function ovActivity(d){
  const a=d.activity||{},day=a.day||{},w=a.week||{},top=a.top||[],ref=a.refused||[],series=a.series||[],n=t=>(t.allowed|0)+(t.asked|0)+(t.denied|0);
  const who=k=>{const key=String(k||'').includes(':')?k:k+':',r=(d.principals||[]).find(x=>x.key===key&&ovMine(x)),i=key.indexOf(':');return {kind:key.slice(0,i),id:key.slice(i+1),name:r?r.name:pmWho(key.slice(0,i),key.slice(i+1))}};
  const total=Math.max(1,n(w));
  return [kHead({title:n(day)?ovN(n(day),'decision')+' today, '+(day.denied?(day.denied|0)+' refused.':'none refused.'):'Nothing was decided today.',
      sub:'This week: '+(w.allowed|0)+' allowed, '+(w.asked|0)+' asked, '+(w.denied|0)+' refused, '+ovN(w.changes,'rule change')+'.',actions:[ovDoor('app:permissions:ledger','See each one')]}),
    kSec({title:'Decisions a day',sub:'The last '+series.length+' days.'},series.some(n)?kDayBars({label:'Decisions a day',parts:['Allowed','Asked you','Refused'],days:series.map(s=>({label:s.day||'',n:[s.allowed|0,s.asked|0,s.denied|0]}))})
      :kText('Nothing was decided in the last '+series.length+' days.')),
    kSplit('1fr',kSec({title:'Who asked the most',sub:'In the last 7 days.'},top.length?kList(top.map(t=>{const p=who(t.who);return kRow({lead:pmFace(p.kind,p.id),title:p.name,sub:ovN(t.n,'decision')+', '+Math.round(100*(t.n|0)/total)+'% of them'+(t.denied?', '+(t.denied|0)+' refused':'')})})):kText('Nothing asked for anything this week.')),
      kSec({title:'Refused most',sub:'In the last 7 days.'},ref.length?kList(ref.map(r=>{const x=kRow({title:pmDoes(r).replace(/^./,c=>c.toUpperCase()),sub:kCount(r.n|0,'time','times')});x.title=(r.action||'')+' '+(r.resource||'');return x})):kText('Nothing was refused this week.'))),
    d.machine?kFold('For a log collector',{},kText('Seven days of the ledger and the security record, as JSON lines.'),kBar({},kBtn('Export the record',null,{href:'/api/oversight/export?days=7',icon:'download'}))):null];
}

/* ---- Reports ---- */
var OV_DAYS=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
async function ovSet(patch){                 /* the schedule saves itself */
  const s=(OVERSIGHT.d||{}).settings||{},body={report:s.report,notify:s.notify,auto_hold:!!s.auto_hold,hour:+s.hour,weekday:+s.weekday,...patch};
  try{const r=await ovApi('/api/oversight/settings','PUT',body);
    if(OVERSIGHT.d)OVERSIGHT.d.settings=r.settings||body;
    toast((r.dropped||[]).length?'Saved, but not '+r.dropped.join(', ')+'.':'Saved.',{kind:(r.dropped||[]).length?'warn':'ok',ms:1800})}
  catch(err){toast(err.message||String(err),{kind:'err'})}
  ovPaint();
}
function ovReports(d){
  const rep=OVERSIGHT.rep;if(rep)return ovReport(rep);
  if(!OVERSIGHT.reports&&!OVERSIGHT._rl){OVERSIGHT._rl=true;ovReportsLoad().then(()=>{OVERSIGHT._rl=false;ovPaint()})}   // a door may land here first
  const s=d.settings||{},list=OVERSIGHT.reports,at=String(s.hour|0).padStart(2,'0')+':00',sel=(label,opts,cur,on)=>kField(label,kSelect(opts.map(([v,l])=>({value:String(v),label:l})),String(cur),on));
  return [kHead({title:s.report==='daily'?'A report is kept every day at '+at+'.':s.report==='weekly'?'A report is kept every '+(OV_DAYS[s.weekday|0]||'week')+' at '+at+'.':'No report is kept on its own.',
      sub:'Each one says what changed since the one before.',actions:[ovBtn(OVERSIGHT.busy==='report'?'Keeping…':'Keep a report now',ovReportKeep,{kind:'primary'})]}),
    kSec({title:'Kept reports'},!list?kText('Reading them…'):!list.length?kEmpty({icon:'inbox',title:'No report has been kept yet',body:'Keep one now, and the next one says what changed.'})
      :kList(list.map(r=>{const x=kRow({title:ovWhen(r.at),sub:r.line||'',meta:[r.new?kChip((r.new|0)+' new','warn'):null,r.resolved?kChip((r.resolved|0)+' settled','ok'):null,r.how==='scheduled'?'On schedule':'By hand'].filter(Boolean),on:()=>ovReportOpen(r.name)});x.dataset.report=r.name;return x}))),
    kSec({title:'When, and what you hear'},kCard({},kGrid(190,sel('Keep a report',[['off','Never'],['daily','Every day'],['weekly','Every week']],s.report,v=>ovSet({report:v})),
        s.report==='weekly'?sel('On',OV_DAYS.map((x,i)=>[i,x]),s.weekday,v=>ovSet({weekday:+v})):null,s.report==='off'?null:sel('At',[...Array(24).keys()].map(h=>[h,String(h).padStart(2,'0')+':00']),s.hour,v=>ovSet({hour:+v})),
        sel('Tell me about',[['off','Nothing'],['critical','Critical only'],['high','High and up'],['medium','Medium and up']],s.notify,v=>ovSet({notify:v}))),
      kCheck('Hold whatever is refused 25 times in ten minutes. It stays held until a person releases it.',s.auto_hold,on=>ovSet({auto_hold:on}))))];
}
function ovReportKeep(){
  return ovDo('report',async()=>{const r=await ovApi('/api/oversight/report','POST',OVERSIGHT.scope==='everyone'?{scope:'everyone'}:{});
    await ovReportsLoad();OVERSIGHT.rep=r.report||null;toast('Saved the report.',{kind:'ok'})});
}
async function ovReportOpen(name){
  try{const r=await ovApi('/api/oversight/report/'+encodeURIComponent(name));OVERSIGHT.rep={...r,name};ovPaint()}
  catch(err){toast(err.message||String(err),{kind:'err'})}
}
/* one report, opened on what changed since the one before it */
function ovReport(rep){
  const c=rep.counts||{},ch=rep.changes||{},nf=ch.new_findings||[],rs=ch.resolved||[],np=ch.new_principals||[],gp=ch.gone_principals||[],sy=ch.systems||[],none=!nf.length&&!rs.length&&!np.length&&!gp.length&&!sy.length;
  const found=(title,rows)=>rows.length?kSec({title},kList(rows.map(f=>{const [a,b]=ovSplit(f.words);const s=/^sys:/.test(f.id||'');return kRow({title:s?a:f.title||'',sub:s?b:f.words||'',meta:[ovLevel(f.level)]})}))):null;
  const all=(rep.findings||[]).filter(f=>!f.ack&&f.level!=='info');
  const who=(title,rows)=>rows.length?kSec({title},kList(rows.map(r=>kRow({title:r.name||r.key||'',sub:r.words||'',meta:[r.what||r.kind||'']})))):null;
  return [kHead({back:{label:'Reports',on:()=>{OVERSIGHT.rep=null;ovPaint()}},eyebrow:'Kept '+ovWhen(rep.at),title:rep.line||'A kept report',
      sub:ch.first?'This is the first report kept, so there is nothing to compare it with.':none?'Nothing changed since '+ovWhen(ch.since)+'.':'What changed since '+ovWhen(ch.since)+'.',
      facts:Object.keys(OV_LEVEL).filter(l=>c[l]|0).map(l=>kChip((c[l]|0)+' '+OV_LEVEL[l].toLowerCase())),
      actions:[kBtn('Download',null,{href:'/api/oversight/report/'+encodeURIComponent(rep.name||'')+'?format=md',icon:'download',title:'As a Markdown file'})]}),
    found('New',nf),found('Settled',rs),who('New here, and can act',np),who('Gone',gp),
    sy.length?kSec({title:'Systems that changed'},kList(sy.map(s=>kRow({title:s.name||'',sub:s.line||'',meta:[ovState(s.was),'then',ovState(s.now)]})))):null,
    all.length&&(ch.first||none)?found('What it found',all):all.length?kFold('Everything it found ('+all.length+')',{},found('',all)):null];
}
