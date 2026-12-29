/* ================= What a goal has so far, and who is on it ===================================================
   goalhas.py. Reported from a goal with a workbook, four scripts and twenty answers behind it: "it is not giving any easier way
   to identify what were the findings what were artifacts what are built and what are the memories built … it can show with a
   certain place on the goal. I mean its irritating I cant find things".

   So there is one place, always the same one: a shelf under the goal's title with four compartments in the same order, Files,
   Built, Findings, Remembered. Each says how many and which is the newest, and opens right there. Nothing on it is anywhere
   else on the page, and it is on the page even while something waits for a yes.

   Built from the kit, text nodes only. GUI and phone: this. SUI: identical. TUI: `bento goals show` lists the same four. */
var GOAL_SHELF=[['files','Files','k_book','#0f766e'],['built','Built','k_puzzle','#1d4ed8'],['findings','Findings','search','#b45309'],['remembered','Remembered','layers','#7c3aed']];
var GOAL_FILE_IC={sheet:['k_layout','#15803d'],doc:['k_book','#1d4ed8'],deck:['image','#c2410c'],picture:['image','#0f766e'],video:['camera','#be185d'],sound:['voice','#7c3aed'],page:['globe','#0369a1'],
  report:['check','#6d5bd0'],study:['search','#b45309'],note:['k_book','#64748b'],data:['k_list','#64748b'],script:['terminal','#1d4ed8']};
var GOAL_READS=['md','txt','csv','tsv','json','jsonl','yaml','yml','log','py','sh','js','html','sql'];

function goalHasAny(g){const n=(g.has||{}).counts||{};return Object.values(n).some(Boolean)}
/* the shelf, and what is open on it */
function goalShelf(g){
  const h=g.has;if(!h||!goalHasAny(g))return null;
  const open=GOALS.shelf===g.id+'/'+(GOALS.shelfAt||'')?GOALS.shelfAt:'',things=belongsRows(g.belongs||{},{tint:goalTint(g)});
  const last={files:(h.files[0]||{}).name,built:(h.scripts[0]||{}).file||((g.belongs||{}).apps||[{}])[0]&&(((g.belongs||{}).apps||[])[0]||{}).name||'',findings:(h.findings[0]||{}).text,remembered:(h.remembered[0]||{}).text};
  const s=kShelf(GOAL_SHELF.map(([id,label,icon,tint])=>({id,label,icon,tint,n:h.counts[id],last:last[id]||''})),open,id=>{GOALS.shelfAt=open===id?'':id;GOALS.shelf=g.id+'/'+GOALS.shelfAt;GOALS.shelfAll=false;goalPaint()});
  s.dataset.shelf=open||'shut';
  if(!open)return s;
  const box={files:goalShelfFiles,built:goalShelfBuilt,findings:goalShelfFindings,remembered:goalShelfRemembered}[open](g,h,things);
  box.dataset.shelfOpen=open;return kStack(s,box);
}
function goalShelfSome(rows,n){
  if(rows.length<=n||GOALS.shelfAll)return kList(rows);
  return kStack(kList(rows.slice(0,n)),kBar({},kBtn('Show all '+rows.length,()=>{GOALS.shelfAll=true;goalPaint()},{size:'sm'})));
}
/* opened where you are: words here, a sheet or a document as its pages, anything else in its own app */
function goalFileOpen(f){return GOAL_READS.includes(f.ext)?pursuitRead({title:f.name||f.file,file:f.path}):fileOpen(f.path,f.ext)}
function goalFileRow(f){
  const [ic,tint]=GOAL_FILE_IC[f.kind]||GOAL_FILE_IC.data;
  const r=kRow({lead:kMark(ic,tint,'sm'),title:f.kind==='script'?f.file:f.name,sub:f.kind==='script'?f.about||'A script':f.words+(f.from&&f.from!==f.name?', from “'+f.from+'”':''),meta:[f.ago],on:()=>goalFileOpen(f)});
  r.dataset.file=f.path;return r;
}
function goalShelfFiles(g,h){
  const at=i=>h.files.filter(f=>f.group===i),[a,b,c]=[at(0),at(1),at(2)];
  if(!h.files.length)return kText('No files yet. What its missions write and what you ask for in its chat lands here.');
  return kStack(a.length?goalShelfSome(a.map(goalFileRow),6):null,
    b.length?kSec({title:'What its missions handed back'},goalShelfSome(b.map(goalFileRow),a.length?4:6)):null,
    c.length?(a.length||b.length?kFold('Data and notes behind it ('+c.length+')',{},kList(c.map(goalFileRow))):goalShelfSome(c.map(goalFileRow),6)):null);
}
function goalShelfBuilt(g,h,things){
  return kStack(things.length?kList(things):null,h.scripts.length?kSec({title:things.length?'Scripts its agents wrote':'',sub:'Press one to read it. Running one is a step of its own.'},goalShelfSome(h.scripts.map(goalFileRow),6)):null,
    !things.length&&!h.scripts.length?kText('Nothing built yet. Ask in its chat for an app, a website or a daily check.'):null,goalLinkBar(g));
}
function goalShelfFindings(g,h){
  const rows=h.findings.map(x=>{const hit=PURSUIT_HIT[x.hit],keep=x.kept?kChip('In memory','ok'):kBtn('Remember it',async()=>{
      const r=await goalDo('keep',()=>goalApi(goalUrl(g.id,'/keep'),'POST',{text:x.text}));if(r){toast('✓ Kept in memory. Your agents hear it from now on.');GOALS.one=r;goalPaint()}},{size:'sm',kind:'quiet'});
    return kRow({lead:kMark('search',GOAL_SHELF[2][3],'sm'),title:x.text,sub:x.from?'From “'+x.from+'”':'',meta:[hit?kChip(hit[0],hit[1]):null].filter(Boolean),acts:[keep]})});
  return kStack(rows.length?goalShelfSome(rows,6):kText('Nothing found out yet. What it learns shows here, with where it came from.'),
    h.looked&&goalThinkOpen(g)?kBar({},kBtn('All '+h.looked+' questions it looked into',()=>goalMind('research'),{size:'sm'})):null);
}
function goalShelfRemembered(g,h){
  return kStack(h.remembered.length?goalShelfSome(h.remembered.map(x=>({lead:kMark('layers',GOAL_SHELF[3][3],'sm'),title:x.text,sub:x.from==='Its chat'?'Kept in its chat':x.from?'Kept during “'+x.from+'”':'You kept this',meta:[x.ago]})),6)
      :kText('Nothing kept in memory yet. Press “Remember it” beside a finding, and your agents hear it from then on.'),
    goalThinkOpen(g)?kBar({},kBtn('What it believes, and how sure it is',()=>goalMind('knows'),{size:'sm',kind:'quiet'})):null);
}
/* a project can be started for it, or one you have linked */
function goalLinkBar(g){
  const spare=((GOALS.d||{}).projects||[]).filter(p=>p.goal!==g.id);
  return kBar({},kBtn('Start a project for it',()=>projStartFor(g),{size:'sm',icon:'plus'}),
    spare.length?kSelect([{value:'',label:'Link a project you have'},...spare.map(p=>({value:p.name,label:p.title}))],'',v=>{if(v)goalDo('link',()=>goalApi(
      '/api/projects/'+encodeURIComponent(v)+'/link','PUT',{goal:g.id})).then(r=>{if(r){toast('✓ '+r.title+' works towards this goal');goalsChanged()}})}):null);
}

/* ---- who is on it: each agent, what it does this minute, or did last ---- */
function goalTeam(g){
  const all=g.people||[];if(all.length<2)return null;
  const lead=all[0],team=all.slice(1),busy=team.filter(p=>p.now),rest=team.filter(p=>!p.now);
  const name=n=>n.charAt(0).toUpperCase()+n.slice(1).replace(/-/g,' ');
  const row=p=>{const d=p.now||p.last;
    const r=kRow({lead:kFace(avatarSrc(p.name)),title:name(p.name)+(p.title||p.department?' · '+[p.title,p.department].filter(Boolean).join(', '):''),
      sub:d?(p.now?(d.asks?'Waiting for your yes: ':''):'Last: ')+d.what+(d.detail?': '+d.detail:'')+(d.mission?'. For “'+d.mission+'”':''):p.does||'On the team, not needed yet.',
      meta:[p.now?kClock(d.since):d?d.when:null,p.now?kChip(d.asks?'Needs your yes':'Working',d.asks?'warn':'ok'):null].filter(Boolean),on:d?()=>missionOpen(d.id,true):null});
    r.dataset.agent=p.name;return r};
  const first=kRow({lead:kFace(avatarSrc('@agent')),title:lead.name,sub:'Decides what comes next and sends the missions out.',meta:[lead.missions?kCount(lead.missions,'mission','missions')+' so far':null].filter(Boolean)});
  const c=kSec({title:'Who is on it',sub:busy.length?(busy.length===1?'One agent is':kSpell(busy.length).replace(/^./,x=>x.toUpperCase())+' agents are')+' working on it now.':'Nobody is working on it this minute.'},
    kList([first,...busy.map(row),...(busy.length?[]:rest.slice(0,3).map(row))]),
    (busy.length?rest:rest.slice(3)).length?kFold(kCount((busy.length?rest:rest.slice(3)).length,'more on the team','more on the team'),{},kList((busy.length?rest:rest.slice(3)).map(row))):null);
  c.dataset.team=busy.length;return c;
}
