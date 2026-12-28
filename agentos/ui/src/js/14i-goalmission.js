/* ================= One mission of a goal: its order, what it did, what it handed back =======================
   goalmission.py, /api/goals/missions/{id}. A goal sends missions out and they do what it says: this page shows the order as it
   was given, who is on it and every step they took, what waits for your yes, what came back and what the goal made of it.
   Where it goes next is the goal's to decide, so the only things to press are: say something is off (the goal hears it),
   answer, and stop it. In Missions (JOBS.view 'mission').

   missionRow() is the one drawing of such a mission in a list: the goal's page and Missions both use it.
   Built from the kit, text nodes only. GUI and phone: this. SUI: identical. TUI: `bento mission show|tell|stop`. */
var GMISSION={id:'',d:null,body:null};
var MISSION_NOW={yes:['you','bell'],working:['busy','zap'],next:['rest','clock'],back:['done','check'],done:['done','check'],failed:['rest','k_alert'],cut:['rest','k_alert'],stopped:['rest','x']};

function missionOpen(id){
  if(GMISSION.id!==id)GMISSION.d=null;
  GMISSION.id=id;JOBS.tab='run';JOBS.view='mission';JOBS.pick='';JOBS.want=null;JOBS.aiDraft=null;
  winRoom(openApp('jobs'),1100);refreshApp('jobs');
}
/* `m` is its goal's thinking, when what waits for a yes can be answered from here. `where` says which goal it is for */
function missionRow(x,m,where){
  const s=x.standing,busy=s.state==='working',ask=m&&(m.waiting||[]).find(a=>(x.asks||[]).includes(a.id)&&a.kind!=='question');
  // in a list of several goals' missions: whose it is comes first, and beside a yes what the yes does, never a bare button
  const line=where?(s.state==='yes'&&x.line?x.line.replace(/\.$/,'')+'. For \u201c'+x.goal.title+'\u201d':[x.goal.title,x.aim&&x.aim.title].filter(Boolean).join(' \u203a ')):x.line;
  const r=kRow({lead:kMark(s.state==='yes'?'bell':s.state==='next'?'clock':['done','back'].includes(s.state)?'check':['failed','cut'].includes(s.state)?'k_alert':'zap',s.state==='yes'?GOAL_TINTS[2]:GOAL_TINTS[1],'sm',busy),
    title:x.title,sub:line,meta:[busy?kClock(x.since):!['yes','next'].includes(s.state)?x.ago:null,kChip(s.words,s.tone)].filter(Boolean),on:()=>missionOpen(x.id),
    acts:s.state==='yes'?(ask?pursuitYes(ask,true):[kBtn('See it',()=>missionOpen(x.id),{size:'sm'})]):null});
  r.dataset.mission=x.id;return r;
}

async function missionRender(body,w){
  const id=GMISSION.id;let d;
  try{d=await goalApi('/api/goals/missions/'+encodeURIComponent(id))}
  catch(e){jobPaint(body,kHead({back:{label:'Missions',on:()=>jobGo('list')},title:'Not here'}),kNote(e.message||String(e),'warn'));return}
  if(GMISSION.id!==id||JOBS.view!=='mission'||JOBS.tab!=='run')return;
  GMISSION.d=d;GMISSION.body=body;jobPaint(body,missionPage(d));
  if(!w)return;
  winTick(w,()=>{if(JOBS.view==='mission'&&JOBS.tab==='run')kTick(body)},1000,{key:'mission-clock',now:false});
  winTick(w,async()=>{const o=GMISSION.d;if(JOBS.view!=='mission'||JOBS.tab!=='run'||!o||!o.open||GMISSION.id!==id)return;
    const n=await goalApi('/api/goals/missions/'+encodeURIComponent(id)).catch(()=>null),same=x=>JSON.stringify(x,(k,v)=>k==='at_now'?undefined:v);
    if(n&&GMISSION.id===id&&JOBS.view==='mission'&&same(n)!==same(GMISSION.d)){GMISSION.d=n;jobPaint(body,missionPage(n))}},3000,{key:'mission',now:false});
}
function missionPage(d){
  const s=d.standing,[tone,icon]=MISSION_NOW[s.state]||MISSION_NOW.next,o=d.order,last=d.rows[d.rows.length-1],going=s.state==='working';
  const box=d.card?pursuitCardBox(d.card):d.waiting.length?kStack(...d.waiting.map(pursuitWaiting)):null;
  const made=d.made_of_it,who=d.who?d.who.charAt(0).toUpperCase()+d.who.slice(1):'';
  return kStack(
    kHead({strip:true,back:{label:'Missions',on:()=>jobGo('list')},eyebrow:'Mission',title:d.title,facts:[kChip(s.words,s.tone),who?who+(d.open?' is on it':' did it'):''].filter(Boolean)}),
    kCard({eyebrow:'What it\u2019s for',title:d.aim?d.aim.title:d.goal.title,sub:d.aim?'Part of your goal: '+(d.goal.target||d.goal.title)+(d.goal.due?', by '+pursuitDay(d.goal.due):''):d.goal.target||'',on:d.goal.id?()=>goalOpen(d.goal.id):null,label:'Open the goal'}),
    kNow({small:true,tone,icon,title:s.state==='yes'?'It needs your yes':s.state==='next'?'About to go out':going&&last?last.what:s.words,line:box?'':going&&last?last.detail:d.line,
      facts:[going||s.state==='yes'?kClock(going&&last&&last.going?last.at:d.since,s.state==='yes'?'Waiting ':'For '):d.ago].filter(Boolean),box,track:d.track}),
    d.off?kCard({selected:true,eyebrow:'It says something is off',title:d.off,sub:'Its goal has heard this and decides what changes.'}):null,
    d.result?kSec({title:'What it handed back',actions:[pursuitFile({title:d.title,file:d.file},'Read all of it')].filter(Boolean)},
      kCard({},d.missing?kNote('Not finished: '+d.missing,'warn'):null,kDoc(missionCut(d.result))),
      made&&made.words?kCard({sunk:true,eyebrow:'What the goal made of it',title:made.words,sub:made.brought||''},(h=>h?kBar({},kChip(h[0],h[1])):null)(PURSUIT_HIT[made.hit])):null):null,
    kGrid(360,
      kCard({eyebrow:'Its order, from the goal',title:o.why?o.why.charAt(0).toUpperCase()+o.why.slice(1):d.title},o.changed?kNote('Changed since: '+o.changed,''):null,kText(o.what),
        kLines([o.expect?'Expected: '+pursuitSoft(o.expect)+'.':'',d.may.length?'May '+d.may.slice(0,3).map(x=>pursuitSoft(x).replace(/^may /,'')).join(', ')+'.':'',d.free?'Runs its calculations without asking.':'','Asks you before anything leaves this computer.'])),
      kCard({eyebrow:d.open?'What it has done so far':'What it did'},d.rows.length?pursuitTrail(d.rows,8):kText(d.open?'It has just gone out. Each thing they do shows here.':'What it did wasn\u2019t kept.'))),
    kNote('It does the work and hands it back. What comes next is decided in the goal.'),
    kBar({},kBtn('Tell the goal something\u2019s off',()=>missionTell(d)),d.open?missionStop(d):null,kBtn('Who does it, and what they may do',()=>goalApi('/api/pursuits/'+encodeURIComponent(d.pid)).then(p=>jobStudio(p.flow,true)).catch(e=>toast(e.message)),{kind:'quiet'})));
}
/* the first of a long one, cut where a paragraph ends */
function missionCut(t){if(t.length<=1800)return t;const at=t.lastIndexOf('\n\n',1800);return t.slice(0,at>600?at:1800).trimEnd()+'\n\n\u2026'}
function missionStop(d){
  const b=kBtn('Stop this mission',async()=>{if(!await osConfirm('Stop \u201c'+d.title+'\u201d?','What it had ready to send is dropped too. The goal decides what to do instead.',{confirmText:'Stop it'}))return;
    try{await goalApi('/api/goals/missions/'+encodeURIComponent(d.id),'POST',{stop:true});toast('Stopped. The goal is deciding again.');refreshApp('jobs');goalsChanged()}catch(e){toast(e.message||String(e),{kind:'err'})}},{kind:'quiet'});
  b.dataset.mission='stop';return b;
}
function missionTell(d){
  const i=kInput({rows:3,max:600,label:'What is off',placeholder:'The room is shut in January, so ask about February.'});
  const go=async()=>{const t=i.value.trim();if(!t)return i.focus();sh.close();
    try{await goalApi('/api/goals/missions/'+encodeURIComponent(d.id),'POST',{tell:t});toast(d.open?'\u2713 The goal hears that now, and so does whoever is on it.':'\u2713 The goal hears that now.');refreshApp('jobs')}catch(e){toast(e.message||String(e),{kind:'err'})}};
  const sh=kSheet({title:'What is off?',sub:'It goes to the goal, which decides whether this mission changes, stops or carries on.',actions:[kBtn('Send',go,{kind:'primary'})]},kField('About \u201c'+d.title+'\u201d',i));
}

/* ---- a mission of your own that feeds a goal ---- */
function missionJoin(flow,title){
  const gs=(PURSUIT.d||{}).goals||[],on=((PURSUIT.d||{}).joins||{})[flow];
  if(!gs.length)return toast('You have no goal yet. Say one in Goals first.',{label:'Open Goals',go:()=>goalStartNew()});
  let pick=on?on.id:gs[0].id;
  const go=async leave=>{sh.close();try{await goalApi(goalUrl(leave?on.id:pick,'/join'),'POST',leave?{flow,leave:true}:{flow});toast(leave?'\u2713 It runs on its own again.':'\u2713 What it brings back goes to that goal from its next run.');await pursuitDrawn()}catch(e){toast(e.message||String(e),{kind:'err'})}};
  const sh=kSheet({title:'Join a goal',sub:'The goal hears what each run brings back, and can say what it needs from it. It keeps running on its own time, and the goal never changes or stops it.',
    actions:[on?kBtn('Leave the goal',()=>go(true),{kind:'quiet'}):null,kBtn('Join it',()=>go(false),{kind:'primary'})].filter(Boolean)},
    kField('Which goal does \u201c'+title+'\u201d help?',kSelect(gs.map(g=>({value:g.id,label:g.title})),pick,v=>{pick=v})));
}
