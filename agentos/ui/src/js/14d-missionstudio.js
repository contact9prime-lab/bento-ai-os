/* Mission Studio: a mission opened as App Studio opens an app (missionview.py, GET
   /api/missions/{name}/detail; `bento job show` in a terminal). Asked as "the mission doesn't
   have the layout that shows the executors like in App Studio … the permissions, the execution
   and what it does; today it is very vague in terms of the flow".
   Your missions down the side, the mission's flow part by part in the middle (when it starts,
   what it is told, the orchestrator, each agent, what it uses itself, where results go), tabs
   for What it does / Executor / Runs, and an inspector for the part you tap. Every permission
   sits with the part that holds it (`grants` keys on the master and on each agent), with its
   switch and what the ledger says it was used for.
   Built with text nodes: the brief, a step's words and an agent's description are model or
   page text. State is `var`: 14a calls in before this file has run. */
var MSTUDIO={sel:'',tab:'flow',pick:'',d:null,runs:null,addOpen:false,body:null};

function jobStudio(name){
  if(typeof JOBS==='undefined')return;
  if(MSTUDIO.sel!==name){MSTUDIO.pick='';MSTUDIO.runs=null;MSTUDIO.d=null}
  MSTUDIO.sel=name;JOBS.view='studio';JOBS.tab='run';
  msRoom(openApp('jobs'));refreshApp('jobs');
}
/* The studio has three columns, as App Studio does at its 1280px. A Missions window narrower than
   that is widened once, where the screen has room; a maximised or snapped window, a phone, and a
   window already wide enough are left alone. Below 1080px the studio stacks its inspector anyway. */
function msRoom(w){
  try{
    if(!w||!w.el||w.max||w.snap||w.fs||document.body.classList.contains('phone'))return;
    const want=1240,have=w.el.offsetWidth,room=window.innerWidth-24;
    if(have>=want||room<=have+40)return;
    const nw=Math.min(want,room);
    w.el.style.width=nw+'px';
    const left=parseInt(w.el.style.left,10)||0;
    if(left+nw>window.innerWidth-12)w.el.style.left=Math.max(12,window.innerWidth-12-nw)+'px';
  }catch(e){}
}
function msEl(t,c,x){const e=document.createElement(t);if(c)e.className=c;if(x!==undefined&&x!==null)e.textContent=String(x);return e}
function msBtn(label,cls,fn,title){const b=msEl('button',cls||'endbtn',label);b.type='button';if(title)b.title=title;b.onclick=fn;return b}
function msPlural(n,w){return n+' '+w+(n===1?'':'s')}
/* What a mission names can be opened from where it is named: an agent opens its editor, an app
   its window, a mission or department its studio, a flow the Flows tab with its steps open. A
   link is read off the permission by the server (missionview.link_of); a gone thing has none. */
function msOpen(l){
  if(!l)return;
  if(l.kind==='agent'&&typeof agentEdit==='function')return agentEdit(l.name);
  if(l.kind==='app'&&l.id)return openApp('ua_'+l.id);
  if(l.kind==='mission')return jobStudio(l.name);
  if(l.kind==='flow'){if(typeof RCD==='object')RCD.steps=l.id;JOBS.tab='flows';JOBS.view='list';return refreshApp('jobs')}
}
function msLinkBtn(text,l){const b=msEl('button','linkbtn ms-link',text);b.type='button';
  b.title={agent:'Open this agent',app:'Open this app',mission:'Open this mission',flow:'Open this flow'}[l.kind]||'Open';
  b.onclick=e=>{e.stopPropagation();msOpen(l)};return b}
/* `text` with the part that names `l` as a button, the rest as text nodes */
function msLinked(text,l){
  const span=msEl('span');const lab=l&&l.label?String(l.label):'';const i=lab?text.indexOf(lab):-1;
  if(i<0){span.textContent=text;if(l)span.append(' ',msLinkBtn('Open',l));return span}
  span.append(text.slice(0,i),msLinkBtn(lab,l),text.slice(i+lab.length));return span}

async function msRender(body){
  MSTUDIO.body=body;
  const name=MSTUDIO.sel;
  if(!name||!JOBS.installed.some(j=>j.name===name)){JOBS.view='list';MSTUDIO.sel='';return renderJobs(body)}
  let d;
  try{d=await apiJSON('/api/missions/'+encodeURIComponent(name)+'/detail')}
  catch(e){body.textContent='';body.append(msEl('div','pad mut',String(e.message||e)));return}
  if(MSTUDIO.sel!==name)return;
  MSTUDIO.d=d;
  if(MSTUDIO.pick&&!msPartOK(d,MSTUDIO.pick))MSTUDIO.pick='';
  const wrap=msEl('div','ms-wrap');
  const tabs=msEl('div','pad ms-apptabs');tabs.innerHTML=jobTabs();wrap.append(tabs);
  const grid=msEl('div','ms');
  grid.append(msSide(d),msMain(d),msInspector(d));
  wrap.append(grid);
  body.textContent='';body.append(wrap);
  if(MSTUDIO.reveal){MSTUDIO.reveal=false;msReveal(grid)}
  if(MSTUDIO.tab==='runs')msLoadRuns(name);
}
function msPartOK(d,p){
  if(['starts','told','master','own','delivers'].includes(p))return true;
  if(p.startsWith('agent:'))return (d.roster||[]).some(m=>'agent:'+m.name===p);
  if(p.startsWith('run:'))return true;
  return false;
}
/* Stacked (a phone, a narrow window) the inspector is under the flow, so a tapped part would
   change something out of sight: the studio's own scroller is moved to it. Side by side it is
   already in view and nothing moves. */
function msReveal(grid){
  const insp=grid.querySelector('.ms-insp');if(!insp)return;
  const g=grid.getBoundingClientRect(),r=insp.getBoundingClientRect();
  if(r.top<g.bottom-60)return;
  grid.scrollTop+=r.top-g.top-8;
}
/* repaint in place after a switch, a part added or a tab picked; the pick and tab are kept */
function msRepaint(){if(MSTUDIO.body&&MSTUDIO.body.isConnected)msRender(MSTUDIO.body)}

/* the side list: every mission, its state at a glance, and the way back */
function msSide(d){
  const side=msEl('aside','ms-side');side.setAttribute('aria-label','Your missions');
  side.append(msBtn('← All missions','endbtn ms-back',()=>{JOBS.view='list';MSTUDIO.sel='';renderJobs(MSTUDIO.body)}));
  const ul=msEl('ul','ms-list');
  JOBS.installed.forEach(j=>{
    const li=msEl('li');
    const st=(j.last||{}).status||'';
    const b=msEl('button','ms-mi'+(j.name===d.name?' on':'')+(j.enabled?'':' off'));b.type='button';
    if(j.name===d.name)b.setAttribute('aria-current','true');
    const dot=msEl('span','ms-dot '+(j.running?'live':!j.enabled?'off':st==='ok'?'ok':st&&st!=='parked'?'bad':''));
    dot.setAttribute('aria-hidden','true');
    const t=msEl('span','ms-mt');t.append(msEl('b','',j.title||j.name));
    t.append(msEl('small','',j.running?'running':!j.enabled?'switched off':st?(st==='parked'?'waiting for you':st)+' · '+jobAgo((j.last||{}).at):'has not run yet'));
    b.append(dot,t);
    b.onclick=()=>{if(j.name!==MSTUDIO.sel){MSTUDIO.sel=j.name;MSTUDIO.pick='';MSTUDIO.runs=null;msRepaint()}};
    li.append(b);ul.append(li)});
  side.append(ul);
  side.append(msBtn('＋ New mission','pact ms-new',()=>{JOBS.view='new';MSTUDIO.sel='';renderJobs(MSTUDIO.body)}));
  return side;
}

/* the middle: who it is, what it does in a few sentences, and the three tabs */
function msMain(d){
  const main=msEl('section','ms-main');
  const top=msEl('header','ms-top');
  const id=msEl('div','ms-id');
  id.append(msEl('h3','',d.title||d.name));
  const sub=msEl('div','ms-idsub');
  const j=JOBS.installed.find(x=>x.name===d.name)||{};
  sub.append(msEl('span','ms-name',d.name));
  sub.append(msEl('span','ms-pill '+(j.running?'live':d.enabled?'on':'off'),j.running?'running':d.enabled?'on':'off'));
  if(j.company)sub.append(msEl('span','ms-co',j.company));
  id.append(sub);top.append(id);
  const acts=msEl('div','ms-acts');
  const sw=msBtn(d.enabled?'Turn off':'Turn on',d.enabled?'endbtn':'pact',async()=>{sw.disabled=true;await enableFlow(d.name,!d.enabled);await jobsLoad();msRepaint()},
    d.enabled?'Stops it and takes back its permissions':'Grants its permissions and arms its starts');
  sw.setAttribute('aria-pressed',d.enabled?'true':'false');
  acts.append(sw);
  if(j.kind!=='desk')acts.append(msBtn('Run now','endbtn',()=>jobRunNow(d.name)));
  acts.append(msBtn('Edit','endbtn',()=>jobEdit(d.name),'Change what it is told, its team and when it starts'));
  acts.append(msBtn('⌖ X-ray','endbtn',()=>stageXray({mission:d.name},'X-ray · '+(d.title||d.name)),'What runs where, drawn on the Stage'));
  top.append(acts);
  main.append(top);
  if(d.summary)main.append(msEl('p','ms-sum',d.summary));
  const tl=msEl('div','ms-tabs');tl.setAttribute('role','tablist');
  [['flow','What it does'],['exec','Executor'],['runs','Runs']].forEach(([k,label])=>{
    const t=msBtn(label,'ms-tab'+(MSTUDIO.tab===k?' on':''),()=>{MSTUDIO.tab=k;msRepaint()});
    t.setAttribute('role','tab');t.setAttribute('aria-selected',MSTUDIO.tab===k?'true':'false');tl.append(t)});
  main.append(tl);
  const pane=msEl('div','ms-pane');pane.setAttribute('role','tabpanel');
  if(MSTUDIO.tab==='exec')pane.append(msExecutor(d));
  else if(MSTUDIO.tab==='runs')pane.append(msRunsPane());
  else pane.append(msFlow(d));
  main.append(pane);
  return main;
}

function msGrantsOf(d,keys){const by={};(d.grants||[]).forEach(g=>{by[g.key]=g});return (keys||[]).map(k=>by[k]).filter(Boolean)}
function msHolds(d,keys){
  const g=msGrantsOf(d,keys).filter(x=>x.effect!=='deny');
  const on=g.filter(x=>x.on!==false).length,u=(d.usage||{}).by_key||{};
  const used=g.reduce((n,x)=>n+((u[x.key]||{}).used||0),0);
  return {on,off:g.length-on,used,
    words:g.length?`may use ${on}${g.length-on?' ('+(g.length-on)+' off)':''}`+(used?` · used ${msPlural(used,'time')}`:''):'holds no permissions of its own'};
}
function msOwnParts(d){
  const P=d.parts||{},out=[];
  (P.sites||[]).forEach(s=>out.push('site '+s.site));
  (P.recordings||[]).forEach(r=>out.push('replays “'+r+'”'));
  (P.tools||[]).forEach(t=>out.push('uses '+t+' itself'));
  (d.calls||[]).forEach(c=>out.push('may start '+c.words+(c.missing?' (gone)':'')));
  if(d.db)out.push('keeps its own database');
  if(d.memory)out.push('memory: '+d.memory);
  if(P.runs_per_day)out.push('at most '+msPlural(P.runs_per_day,'run')+' a day');
  return out;
}

/* What it does: the flow, top to bottom, each part a button that fills the inspector */
function msFlow(d){
  const root=msEl('ol','ms-flow');
  const node=(part,kind,title,lines,extra)=>{
    const li=msEl('li','ms-step ms-at-'+kind);
    const b=msEl('button','ms-node'+(MSTUDIO.pick===part?' on':''));b.type='button';
    b.setAttribute('aria-pressed',MSTUDIO.pick===part?'true':'false');
    b.append(msEl('span','ms-k',title));
    (lines||[]).filter(Boolean).forEach(l=>b.append(msEl('span','ms-l',l)));
    if(extra)b.append(extra);
    b.onclick=()=>{MSTUDIO.pick=MSTUDIO.pick===part?'':part;MSTUDIO.reveal=!!MSTUDIO.pick;msRepaint()};
    li.append(b);root.append(li);return li};
  node('starts','starts','Starts',(d.starts||[]).slice(0,3).map(s=>s.words+(s.armed?'':' (waits until you turn it on)')));
  const told=(d.told||'').trim();
  node('told','told','What it is told',[told?(told.length>160?told.slice(0,160)+'…':told):'(nothing written yet)']);
  const mh=msHolds(d,(d.master||{}).grants);const lim=d.limits||{};
  node('master','master','Orchestrator',[(d.master||{}).name+' '+(d.master||{}).words+'.',
    mh.words,`at most ${lim.steps||'?'} steps, ${lim.hand_overs||'?'} hand-overs, ${Math.round((lim.seconds||0)/60)||'?'} minutes a run`]);
  const team=d.roster||[];
  if(team.length){
    const li=msEl('li','ms-step ms-at-team');
    li.append(msEl('span','ms-k ms-teamk','Its team: '+msPlural(team.length,'agent')));
    const row=msEl('div','ms-cards');
    team.forEach(m=>{
      const part='agent:'+m.name;
      const c=msEl('button','ms-card'+(MSTUDIO.pick===part?' on':'')+(m.missing?' gone':''));c.type='button';
      c.setAttribute('aria-pressed',MSTUDIO.pick===part?'true':'false');
      const hd=msEl('span','ms-ch');
      if(typeof avatarImg==='function'&&!m.linked){const s=msEl('span','ms-face');s.innerHTML=avatarImg(m.name,'av-tool');hd.append(s)}
      hd.append(msEl('b','',m.name));c.append(hd);
      c.append(msEl('span','ms-l',m.missing?'not on this machine any more':(m.why||m.about||'')));
      if(m.brain)c.append(msEl('span','ms-l ms-brain',m.brain));
      c.append(msEl('span','ms-l ms-may',m.linked?'answers under its own team’s permissions':msHolds(d,m.grants).words));
      c.onclick=()=>{MSTUDIO.pick=MSTUDIO.pick===part?'':part;MSTUDIO.reveal=!!MSTUDIO.pick;msRepaint()};
      row.append(c)});
    li.append(row);root.append(li);
  }
  const own=msOwnParts(d);
  if(own.length)node('own','own','What it uses itself',own.slice(0,5).concat(own.length>5?['and '+(own.length-5)+' more']:[]));
  else node('own','own','What it uses itself',['nothing of its own yet. Tap to add a site, a recording, a tool, another mission or a run limit.']);
  node('delivers','delivers','Delivers',(d.delivers||[]).map(s=>s.words));
  return root;
}

/* one permission as a row: its words, what it was used for, and its switch */
function msGrantRow(d,x){
  const u=(d.usage||{}).by_key||{};
  const li=msEl('li','ms-g'+(x.effect==='deny'?' deny':'')+(x.on===false?' off':''));
  const tx=msEl('div','ms-gt');
  const said=x.say||((x.effect==='deny'?'never: ':'')+x.action+' on '+x.resource);
  const s=x.link?msLinked(said,x.link):msEl('span','',said);
  s.title=x.action+' on '+x.resource+(x.note?' · '+x.note:'');tx.append(s);
  const k=u[x.key]||{};
  if(x.effect!=='deny')tx.append(msEl('small','ms-use',k.used?`used ${msPlural(k.used,'time')}, last ${jobAgo(k.last)}`
    +(k.refused?` · refused ${k.refused}`:''):(k.refused?`refused ${k.refused}`:'not used yet')));
  li.append(tx);
  if(x.effect!=='deny'){
    const sw=msBtn(x.on===false?'Turn on':'Turn off','endbtn ms-sw',()=>msExecSet(d.name,x.key,x.on===false));
    sw.setAttribute('aria-pressed',x.on===false?'false':'true');li.append(sw)}
  return li;
}
function msGrantList(d,keys,empty){
  const g=msGrantsOf(d,keys);
  if(!g.length)return msEl('p','ms-p mut',empty||'It holds no permissions of its own.');
  const ul=msEl('ul','ms-gl');g.forEach(x=>ul.append(msGrantRow(d,x)));return ul;
}

/* Executor: every permission, grouped by who holds it, then what was refused and what you can add */
function msExecutor(d){
  const box=msEl('div','ms-exec');
  const u=d.usage||{days:30};
  box.append(msEl('p','ms-p',`What this mission may use, who holds each permission, and what it used in the last ${u.days||30} days. Turn any of it off here.`));
  const grp=(title,sub,keys,empty,link)=>{const s=msEl('section','ms-grp');const h=msEl('div','ms-gh');
    const t=msEl('b');t.append(link?msLinkBtn(title,link):title);h.append(t);
    if(sub)h.append(msEl('small','mut',sub));s.append(h,msGrantList(d,keys,empty));box.append(s)};
  grp('Orchestrator',(d.master||{}).name,(d.master||{}).grants,'Nothing of its own: it only hands work to its team.');
  (d.roster||[]).forEach(m=>{
    if(m.linked){const s=msEl('section','ms-grp');const h=msEl('div','ms-gh');h.append(msEl('b','',m.name),msEl('small','mut','on a linked team'));
      s.append(h,msEl('p','ms-p mut','Its team’s own permissions decide what it does. This mission may only ask it.'));box.append(s);return}
    grp(m.name,m.brain||'',m.grants,'',m.missing?null:{kind:'agent',name:m.name,label:m.name})});
  if((u.refused||[]).length){
    const s=msEl('section','ms-grp ms-refused');s.append(msEl('b','','Refused, not in its executor'));
    const ul=msEl('ul','ms-gl');u.refused.forEach(r=>{const li=msEl('li','ms-g');
      const rs=msEl('span','',r.say||`${r.action} on ${r.resource}`);rs.title=`${r.action} on ${r.resource}`;li.append(rs,msEl('small','ms-use',`${msPlural(r.times,'time')}, last ${jobAgo(r.last)}`));ul.append(li)});
    s.append(ul);box.append(s)}
  box.append(msAddBox(d));
  return box;
}

/* add to and take from its own hands: sites, recordings, its own tools, a run limit (flows.set_parts) */
function msAddBox(d){
  const P=d.parts||{sites:[],recordings:[],tools:[],runs_per_day:0,calls:[]};
  P.sites=P.sites||[];P.recordings=P.recordings||[];P.tools=P.tools||[];P.calls=P.calls||[];
  const add=msEl('details','ms-add');add.append(msEl('summary','','Add to it: a site, a recording, a tool, a mission or department, a run limit'));
  if(MSTUDIO.addOpen)add.open=true;add.ontoggle=()=>{MSTUDIO.addOpen=add.open};
  const chips=(items,label,del)=>{const w=msEl('div','ms-chips');items.forEach((it,i)=>{const c=msEl('span','ms-chip',label(it));
    const x=msBtn('✕','ms-x',()=>del(i));x.setAttribute('aria-label','Take out '+label(it));c.append(x);w.append(c)});return w};
  const row=(title,info)=>{const r=msEl('div','ms-addrow');r.append(msEl('b','',title));if(info)r.append(msEl('small','mut',info));add.append(r);return r};
  const MODE={read:'reads only',ask:'acts, asks before posting',auto:'acts and posts on its own'};
  const r1=row('Sites it works on','in your signed-in browser');
  r1.append(chips(P.sites,s=>s.site+' · '+MODE[s.mode||'ask'],i=>msExecParts(d.name,{sites:P.sites.filter((_,j)=>j!==i)})));
  const f1=msEl('div','ms-form');const si=msEl('input');si.placeholder='suno.com';si.setAttribute('aria-label','Site');
  const sm=msEl('select');Object.keys(MODE).forEach(k=>{const o=msEl('option','',MODE[k]);o.value=k;if(k==='ask')o.selected=true;sm.append(o)});
  sm.setAttribute('aria-label','What it may do there');
  f1.append(si,sm,msBtn('Add','endbtn',()=>{const v=si.value.trim();if(v)msExecParts(d.name,{sites:[...P.sites,{site:v,mode:sm.value}]})}));r1.append(f1);
  const r2=row('Recordings it may replay','kept in the Web window');
  r2.append(chips(P.recordings,n=>n,i=>msExecParts(d.name,{recordings:P.recordings.filter((_,j)=>j!==i)})));
  const f2=msEl('div','ms-form');const rs=msEl('select');rs.setAttribute('aria-label','Recording');rs.append(msEl('option','','Pick one…'));
  f2.append(rs,msBtn('Add','endbtn',()=>{if(rs.value)msExecParts(d.name,{recordings:[...P.recordings,rs.value]})}));r2.append(f2);
  apiJSON('/api/recordings').then(x=>{(x.recordings||[]).map(r=>r.name).filter(n=>n&&!P.recordings.includes(n)).forEach(n=>{const o=msEl('option','',n);o.value=n;rs.append(o)})}).catch(()=>{});
  const r3=row('Tools it uses itself','without handing the step to an agent');
  r3.append(chips(P.tools,n=>n,i=>msExecParts(d.name,{tools:P.tools.filter((_,j)=>j!==i)})));
  const f3=msEl('div','ms-form');const ti=msEl('input');ti.placeholder='run_python, notify or mcp:server';ti.setAttribute('aria-label','Tool');
  f3.append(ti,msBtn('Add','endbtn',()=>{const v=ti.value.split(/[\s,]+/).filter(Boolean);if(v.length)msExecParts(d.name,{tools:[...P.tools,...v]})}));r3.append(f3);
  const r5=row('Missions and departments it may start','each runs as its own mission and answers back');
  const said={};(d.calls||[]).forEach(c=>{said[c.name]=c.words});
  r5.append(chips(P.calls,n=>said[n]||n,i=>msExecParts(d.name,{calls:P.calls.filter((_,j)=>j!==i)})));
  const f5=msEl('div','ms-form');const cs=msEl('select');cs.setAttribute('aria-label','Mission or department');cs.append(msEl('option','','Pick one…'));
  f5.append(cs,msBtn('Add','endbtn',()=>{if(cs.value)msExecParts(d.name,{calls:[...P.calls,cs.value]})}));r5.append(f5);
  apiJSON('/api/flows').then(x=>{(x.flows||[]).filter(f=>f.name&&f.name!==d.name&&!P.calls.includes(f.name)).forEach(f=>{
    const dept=/-desk$/.test(f.name)&&(f.description||'').split(':')[0].trim();
    const o=msEl('option','',dept?'the '+dept+' department':f.name);o.value=f.name;cs.append(o)})}).catch(()=>{});
  const r4=row('Runs a day at most','0 is no limit');
  const f4=msEl('div','ms-form');const ni=msEl('input');ni.type='number';ni.min=0;ni.max=96;ni.value=P.runs_per_day||0;ni.setAttribute('aria-label','Runs a day at most');
  f4.append(ni,msBtn('Save','endbtn',()=>msExecParts(d.name,{runs_per_day:Math.max(0,+ni.value||0)})));r4.append(f4);
  return add;
}
async function msExecParts(name,parts){
  const r=await fetch('/api/missions/'+encodeURIComponent(name)+'/executor/parts',{method:'PUT',
    headers:{'Content-Type':'application/json'},body:JSON.stringify(parts)});
  const x=await r.json().catch(()=>({}));
  if(!r.ok)return toast(x.error||'could not change it',{kind:'err'});
  toast('Its executor is updated');MSTUDIO.addOpen=true;msRepaint();
}
async function msExecSet(name,key,on){
  const r=await fetch('/api/missions/'+encodeURIComponent(name)+'/executor',{method:'PUT',
    headers:{'Content-Type':'application/json'},body:JSON.stringify({key,on})});
  const x=await r.json().catch(()=>({}));
  if(!r.ok)return toast(x.error||'could not change it',{kind:'err'});
  toast(on?'Turned on for this mission':'Turned off for this mission');msRepaint();
}

/* Runs: what it did, newest first (runlog.history, the same rows as Missions → History) */
async function msLoadRuns(name){
  if(MSTUDIO.runs&&MSTUDIO.runs.name===name)return;
  try{const x=await apiJSON('/api/missions/history?mission='+encodeURIComponent(name)+'&limit=40');
    MSTUDIO.runs={name,rows:(x.runs||[]).filter(r=>r.mission===name)}}
  catch(e){MSTUDIO.runs={name,rows:[],error:String(e.message||e)}}
  if(MSTUDIO.sel===name&&MSTUDIO.tab==='runs')msRepaint();
}
function msRunsPane(){
  const box=msEl('div','ms-runs');
  const R=MSTUDIO.runs;
  if(!R||R.name!==MSTUDIO.sel){box.append(msEl('p','ms-p mut','Reading…'));return box}
  if(R.error){box.append(msEl('p','ms-p',R.error));return box}
  if(!R.rows.length){box.append(msEl('p','ms-p mut','It has not run yet. Run now starts it once, so you can see it work.'));return box}
  const ul=msEl('ul','ms-rl');
  R.rows.forEach(r=>{
    const part='run:'+(r.run_id||r.id);
    const b=msEl('button','ms-run'+(MSTUDIO.pick===part?' on':''));b.type='button';
    b.setAttribute('aria-pressed',MSTUDIO.pick===part?'true':'false');
    b.append(msEl('span','ms-st '+(r.status||''),r.status||'?'));
    const t=msEl('span','ms-rt');
    t.append(msEl('b','',(typeof jobHistWhen==='function'?jobHistWhen(r.started_at):jobAgo(r.started_at))+' · '+(r.started_by||'')));
    const bits=[r.seconds?Math.round(r.seconds)+' s':'',r.tokens?r.tokens.toLocaleString()+' tokens':''].filter(Boolean).join(' · ');
    if(bits)t.append(msEl('small','',bits));
    if(r.said)t.append(msEl('small','ms-said',r.said));
    b.append(t);
    b.onclick=()=>{MSTUDIO.pick=MSTUDIO.pick===part?'':part;MSTUDIO.reveal=!!MSTUDIO.pick;msRepaint()};
    const li=msEl('li');li.append(b);ul.append(li)});
  box.append(ul);
  box.append(msBtn('Open in History','endbtn',()=>jobHistoryFor({mission:MSTUDIO.sel})));
  return box;
}

/* the inspector: whatever part is picked, or the last run step by step */
function msInspector(d){
  const box=msEl('aside','ms-insp');box.setAttribute('aria-label','Inspector');box.setAttribute('aria-live','polite');
  const p=MSTUDIO.pick;
  const head=(k,t)=>{const h=msEl('div','ms-ih');h.append(msEl('span','ms-ik',k),msEl('b','',t));
    if(p)h.append(msBtn('✕','ms-x ms-iclose',()=>{MSTUDIO.pick='';msRepaint()}));box.append(h)};
  const list=items=>{const ul=msEl('ul','ms-il');items.filter(Boolean).forEach(x=>{const li=msEl('li');
    if(typeof x==='string')li.textContent=x;else li.append(x);ul.append(li)});box.append(ul)};
  if(p==='starts'){
    head('Part','Starts');
    list((d.starts||[]).map(s=>s.words+(s.armed?'':' (waits until you turn it on)')+(s.fires?` · started it ${msPlural(s.fires,'time')}`:'')));
    box.append(msEl('p','ms-p mut','Change when it starts in Edit.'));
    box.append(msBtn('Edit','endbtn',()=>jobEdit(d.name)));
  }else if(p==='told'){
    head('Part','What it is told');
    box.append(msEl('div','ms-told',d.told||'(nothing written yet)'));
    box.append(msBtn('Edit','endbtn',()=>jobEdit(d.name)));
  }else if(p==='master'){
    const lim=d.limits||{};
    head('Orchestrator',(d.master||{}).name);
    box.append(msEl('p','ms-p',(d.master||{}).words+'.'));
    list([`At most ${lim.steps||'?'} steps, ${lim.hand_overs||'?'} hand-overs and ${Math.round((lim.seconds||0)/60)||'?'} minutes a run.`,
      lim.autonomy?'Autonomy at most: '+lim.autonomy:'',
      (d.own||{}).runs_per_day?`Today: ${(d.own||{}).runs_today||0} of the ${msPlural(d.own.runs_per_day,'run')} it may have.`:'']);
    box.append(msEl('b','ms-isub','What it may use'));
    box.append(msGrantList(d,(d.master||{}).grants,'Nothing of its own: it only hands work to its team.'));
  }else if(p.startsWith('agent:')){
    const m=(d.roster||[]).find(x=>'agent:'+x.name===p)||{};
    head('Agent',m.name||'');
    if(typeof avatarImg==='function'&&!m.linked){const s=msEl('div','ms-iface');s.innerHTML=avatarImg(m.name,'av-tool');box.append(s)}
    if(m.missing)box.append(msEl('p','ms-p','This agent is not on this machine any more. The mission hands it nothing until you add it back or change the team in Edit.'));
    if(m.name&&!m.missing&&!m.linked)box.append(msBtn('Open @'+m.name,'endbtn ms-openag',()=>msOpen({kind:'agent',name:m.name})));
    if(m.why)box.append(msEl('p','ms-p','On this mission: '+m.why));
    if(m.about&&m.about!==m.why)box.append(msEl('p','ms-p mut',m.about));
    list([m.brain?'Thinks with '+m.brain:'',(m.tools||[]).length?'Can use '+m.tools.join(', '):'']);
    box.append(msEl('b','ms-isub','What it may use on this mission'));
    if(m.linked)box.append(msEl('p','ms-p mut','Its own team’s permissions decide. This mission may only ask it.'));
    else box.append(msGrantList(d,m.grants));
  }else if(p==='own'){
    head('Part','What it uses itself');
    const own=msOwnParts(d);
    if(own.length)list(own);else box.append(msEl('p','ms-p mut','Nothing yet.'));
    box.append(msAddBox(d));
  }else if(p==='delivers'){
    head('Part','Delivers');
    list((d.delivers||[]).map(s=>s.words));
    box.append(msBtn('Edit','endbtn',()=>jobEdit(d.name)));
  }else if(p.startsWith('run:')){
    const id=p.slice(4);const r=((MSTUDIO.runs||{}).rows||[]).find(x=>(x.run_id||x.id)===id)||{};
    head('Run',(r.status||'?')+(r.started_at?' · '+jobAgo(r.started_at):''));
    list([r.started_by,r.seconds?'took '+Math.round(r.seconds)+' s':'',r.tokens?r.tokens.toLocaleString()+' tokens':'']);
    if(r.said)box.append(msEl('div','ms-told',r.said));
    if(r.run_id){const a=msEl('a','endbtn','⤓ JSON');a.href='/api/trace/run/'+encodeURIComponent(r.run_id);a.setAttribute('download','');
      a.title='Download what this run did as JSON';box.append(a)}
    if(d.last&&r.run_id&&(d.last.run_id===r.run_id))msRunSteps(box,d.last);
  }else{
    head('Last run',d.last?(d.last.status||'?')+' · '+jobAgo(d.last.started):'none yet');
    if(!d.last){box.append(msEl('p','ms-p mut','It has not run yet. Tap any part of the flow to see what it may do.'));
      box.append(msBtn('Run now','pact',()=>jobRunNow(d.name)));return box}
    box.append(msEl('p','ms-p mut',(d.last.tokens||0).toLocaleString()+' tokens. Tap any part of the flow to see what it may do.'));
    msRunSteps(box,d.last);
  }
  return box;
}
function msRunSteps(box,l){
  const u=msEl('ol','ms-steps');(l.steps||[]).forEach(s=>{const li=msEl('li','ms-s-'+s.kind);
    const d=MSTUDIO.d||{};const agent=(d.roster||[]).some(m=>m.name===s.who&&!m.missing&&!m.linked);
    if(s.who){const b=msEl('b');b.append(agent?msLinkBtn(s.who,{kind:'agent',name:s.who}):s.who);li.append(b,' ')}
    li.append(document.createTextNode(s.text));u.append(li)});
  if((l.steps||[]).length)box.append(u);
  if(l.more)box.append(msEl('p','ms-p mut',`…and ${l.more} more steps.`));
}
