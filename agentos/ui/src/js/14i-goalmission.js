/* ================= One mission of a goal: its order, what it did, what it handed back =======================
   goalmission.py, /api/goals/missions/{id}. A goal sends missions out and they do what it says: this page shows the order as it
   was given, who is on it and every step they took, what waits for your yes, what came back and what the goal made of it.
   Where it goes next is the goal's to decide, so the only things to press are: say something is off (the goal hears it),
   answer, and stop it. In Missions (JOBS.view 'mission').

   A goal and its missions are one thread you can follow both ways. From the goal's page a mission opens in that window, beside
   the goal's chat, and Back is the goal. Wherever it opens, its page starts with where it sits (kThread: the goal and how far it
   is, the smaller goal, this mission), and ends with what the goal made of it and what the goal sent next.

   missionRow() is the one drawing of such a mission in a list: the goal's page and Missions both use it.
   Built from the kit, text nodes only. GUI and phone: this. SUI: identical. TUI: `bento mission show|tell|stop`. */
var GMISSION={id:'',d:null,body:null};
var MISSION_NOW={yes:['you','bell'],working:['busy','zap'],next:['rest','clock'],back:['done','check'],done:['done','check'],failed:['rest','k_alert'],cut:['rest','k_alert'],stopped:['rest','x']};

/* `here` is the goal's own page saying so: it opens there. From anywhere else it opens in Missions */
function missionOpen(id,here){
  const g=typeof GOALS!=='undefined'&&GOALS&&GOALS.one,m=g&&!g.error&&goalThinkOpen(g);
  if(here&&m&&goalRoot()&&[...(m.sent||[]),...(m.missions||[])].some(x=>x.id===id)){
    if(GOALS.mid!==id)GOALS.md=null;
    GOALS.view='mission';GOALS.mid=id;goalPaint();goalLoad();return;
  }
  if(GMISSION.id!==id)GMISSION.d=null;
  GMISSION.id=id;JOBS.tab='run';JOBS.view='mission';JOBS.pick='';JOBS.want=null;JOBS.aiDraft=null;
  winRoom(openApp('jobs'),1100);refreshApp('jobs');
}
/* `m` is its goal's thinking, when what waits for a yes can be answered from here. `where` is Missions, where its goal is the
   heading above it: there the smaller goal it is for comes first. On the goal's page it hangs from that smaller goal already */
function missionRow(x,m,where){
  const s=x.standing,busy=s.state==='working',ask=m&&(m.waiting||[]).find(a=>(x.asks||[]).includes(a.id)&&a.kind!=='question');
  const who=x.who&&['working','yes'].includes(s.state)?x.who.charAt(0).toUpperCase()+x.who.slice(1):'';
  // beside a yes: what the yes does, never a bare button. Who has it is said while somebody has
  const line=[where&&s.state!=='yes'&&x.aim?x.aim.title:'',[who,x.line].filter(Boolean).join(' \u00b7 ')].filter(Boolean).join(' \u203a ');
  const r=kRow({lead:kMark(s.state==='yes'?'bell':s.state==='next'?'clock':['done','back'].includes(s.state)?'check':['failed','cut'].includes(s.state)?'k_alert':'zap',s.state==='yes'?GOAL_TINTS[2]:GOAL_TINTS[1],'sm',busy),
    title:x.title,sub:line,meta:[busy?kClock(x.since):!['yes','next'].includes(s.state)?x.ago:null,kChip(s.words,s.tone)].filter(Boolean),on:()=>missionOpen(x.id,!where),
    acts:s.state==='yes'?(ask?pursuitYes(ask,true):[kBtn('See it',()=>missionOpen(x.id,!where),{size:'sm'})]):null});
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
/* after something on the page was done: whichever window shows it reads it again */
function missionAgain(){refreshApp('jobs');if(typeof GOALS!=='undefined'&&GOALS&&GOALS.view==='mission'&&goalRoot())goalLoad()}
/* where it sits: its goal and how far that is, the smaller goal it is for, and this mission. Each part before the last is a door */
function missionThread(d,toGoal){
  const g=d.goal,a=d.aim,s=d.standing,who=d.who?d.who.charAt(0).toUpperCase()+d.who.slice(1):'';
  const t=kThread([
    {eyebrow:'Goal',title:g.title,sub:g.progress||g.target||'',frac:g.frac,on:g.id?()=>toGoal(''):null,label:'Open the goal'},
    a?{eyebrow:a.at?'Smaller goal '+a.at+' of '+a.of:'Smaller goal',title:a.title,sub:a.words||(a.done_when?'Until '+pursuitSoft(a.done_when):''),frac:a.frac,on:g.id?()=>toGoal(a.id):null,label:'See it on the way there'}:null,
    {eyebrow:'This mission',title:s.words,sub:who?who+(d.open?' is on it':' did it'):d.ago||'',here:true}]);
  t.dataset.thread=d.id;return t;
}
/* `at` is the page it is drawn on: {back, here, toGoal} from the goal's own window, nothing from Missions */
function missionPage(d,at){
  at=at||{};
  const s=d.standing,[tone,icon]=MISSION_NOW[s.state]||MISSION_NOW.next,o=d.order,last=d.rows[d.rows.length-1],going=s.state==='working';
  const toGoal=at.toGoal||(aim=>goalOpenAt(d.goal.id,aim)),near=l=>kList(l.map(x=>missionRow(x,null,at.here?'':'list')));
  const box=d.card?pursuitCardBox(d.card):d.waiting.length?kStack(...d.waiting.map(pursuitWaiting)):null;
  const made=d.made_of_it;
  return kStack(
    kHead({strip:true,back:at.back||{label:'Missions',on:()=>jobGo('list')},eyebrow:'Mission',title:d.title}),
    missionThread(d,toGoal),
    kNow({small:true,tone,icon,title:s.state==='yes'?'It needs your yes':s.state==='next'?'About to go out':going&&last?last.what:s.words,line:box?'':going&&last?last.detail:d.line,
      facts:[going||s.state==='yes'?kClock(going&&last&&last.going?last.at:d.since,s.state==='yes'?'Waiting ':'For '):d.ago].filter(Boolean),box,track:d.track}),
    d.off?kCard({selected:true,eyebrow:'It says something is off',title:d.off,sub:'Its goal has heard this and decides what changes.'}):null,
    d.result?kSec({title:'What it handed back',actions:[pursuitFile({title:d.title,file:d.file},'Read all of it')].filter(Boolean)},
      kCard({},d.missing?kNote('Not finished: '+d.missing,'warn'):null,kDoc(missionCut(d.result))),
      made&&made.words?kCard({sunk:true,eyebrow:'What the goal made of it',title:made.words,sub:made.brought||''},(h=>h?kBar({},kChip(h[0],h[1])):null)(PURSUIT_HIT[made.hit])):null,
      // and so the loop closes: what the goal sent once this was back
      (d.then||[]).length?(c=>{c.dataset.then=d.then.length;return c})(kStack(kText(d.then.length===1?'Then the goal sent:':'Then the goal sent these:',true),near(d.then))):null):null,
    kGrid(360,
      kCard({eyebrow:'Its order, from the goal',title:o.why?o.why.charAt(0).toUpperCase()+o.why.slice(1):d.title},o.changed?kNote('Changed since: '+o.changed,''):null,kText(o.what),
        kLines([o.expect?'Expected: '+pursuitSoft(o.expect)+'.':'',d.may.length?'May '+d.may.slice(0,3).map(x=>pursuitSoft(x).replace(/^may /,'')).join(', ')+'.':'',d.free?'Runs its calculations without asking.':'','Asks you before anything leaves this computer.'])),
      kCard({eyebrow:d.open?'What it has done so far':'What it did'},d.rows.length?pursuitTrail(d.rows,8):kText(d.open?'It has just gone out. Each thing they do shows here.':'What it did wasn\u2019t kept.'))),
    (d.beside||[]).length?(c=>{c.dataset.beside=d.beside.length;return c})(kSec({title:'Also out for this goal',sub:'Sent by the same goal, and still open.'},near(d.beside))):null,
    kNote('It does the work and hands it back. What comes next is decided in the goal.'),
    kBar({},kBtn('Tell the goal something\u2019s off',()=>missionTell(d)),d.open?missionStop(d):null,kBtn('Who does it, and what they may do',()=>goalApi('/api/pursuits/'+encodeURIComponent(d.pid)).then(p=>jobStudio(p.flow,true)).catch(e=>toast(e.message)),{kind:'quiet'})));
}
/* the first of a long one, cut where a paragraph ends */
function missionCut(t){if(t.length<=1800)return t;const at=t.lastIndexOf('\n\n',1800);return t.slice(0,at>600?at:1800).trimEnd()+'\n\n\u2026'}
function missionStop(d){
  const b=kBtn('Stop this mission',async()=>{if(!await osConfirm('Stop \u201c'+d.title+'\u201d?','What it had ready to send is dropped too. The goal decides what to do instead.',{confirmText:'Stop it'}))return;
    try{await goalApi('/api/goals/missions/'+encodeURIComponent(d.id),'POST',{stop:true});toast('Stopped. The goal is deciding again.');missionAgain();goalsChanged()}catch(e){toast(e.message||String(e),{kind:'err'})}},{kind:'quiet'});
  b.dataset.mission='stop';return b;
}
function missionTell(d){
  const i=kInput({rows:3,max:600,label:'What is off',placeholder:'The room is shut in January, so ask about February.'});
  const go=async()=>{const t=i.value.trim();if(!t)return i.focus();sh.close();
    try{await goalApi('/api/goals/missions/'+encodeURIComponent(d.id),'POST',{tell:t});toast(d.open?'\u2713 The goal hears that now, and so does whoever is on it.':'\u2713 The goal hears that now.');missionAgain()}catch(e){toast(e.message||String(e),{kind:'err'})}};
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
