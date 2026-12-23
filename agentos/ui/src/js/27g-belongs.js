/* ================= What belongs together: a goal, its projects, and what was made for either ======
   One answer (agentos/together.py), drawn the same way wherever it shows: a project's page, a goal's
   page, a mission's page, App Studio's list and the Missions list. Asked as "now we have Projects,
   Goals, Missions, Chat, Apps, do they work together properly?": each knew itself and none knew the
   others. Built from the kit and nothing else.

   GUI: this. TUI: `bento goals`, `bento project` and `bento job show` say the same rows.
   SUI: the same page; nothing here touches the compositor. */
var BELONGS={d:null,at:0,p:null};

/* Which project and goal every app and mission is for, for the lists. Asked for at most every few
   seconds: a list repaints on every save anywhere. */
function belongsLoad(then){
  if(BELONGS.p)return BELONGS.p.then(()=>then&&then());
  if(BELONGS.d&&Date.now()-BELONGS.at<4000)return;
  const was=JSON.stringify(BELONGS.d);
  BELONGS.p=apiJSON('/api/together').then(d=>{BELONGS.d=d;BELONGS.at=Date.now()}).catch(()=>{BELONGS.at=Date.now()}).finally(()=>{BELONGS.p=null});
  return BELONGS.p.then(()=>{if(then&&JSON.stringify(BELONGS.d)!==was)then()});
}
function belongsOf(kind,id){return ((BELONGS.d||{})[kind==='app'?'apps':'missions']||{})[id]||{}}
/* The way back, as names to tap: "For Paper Box" beside a mission or an app. */
function belongsBack(b){
  const out=[];
  if(b&&b.project)out.push(kInLink(b.project.title,()=>belongsProject(b.project.name),'Open this project'));
  if(b&&b.goal)out.push(kInLink(b.goal.title,()=>goalOpen(b.goal.id),'Open this goal'));
  return out;
}
/* The same as one quiet line for a card: "For Paper Box" */
function belongsLine(b){const l=belongsBack(b);return l.length?kLinks('For',l):null}
function belongsProject(name){openApp('projects');projOpen(name)}
/* One row a thing. `off(app)` adds a way to say an app isn't this project's. */
function belongsRows(b,o){
  o=o||{};const rows=[];
  (b.projects||[]).forEach(p=>rows.push({lead:kMark(projIcon(p.kind_icon),p.tint,'sm'),title:p.title,sub:p.kind_label+', a project',on:()=>belongsProject(p.name)}));
  (b.apps||[]).forEach(a=>rows.push({lead:kAppMark(a.icon,a.name,a.id),title:a.name,sub:'An app',
    // a row that is a button can't hold one, so with something to take off it has two
    on:o.off?null:()=>madeOpenApp(a),meta:o.off?[kBtn('Open',()=>madeOpenApp(a),{size:'sm'}),
      kBtn('Take off',()=>o.off(a),{size:'sm',kind:'quiet',title:'It stays one of your apps'})]:[]}));
  (b.missions||[]).forEach(m=>rows.push({lead:kMark('k_flag',o.tint||'#2563eb','sm'),title:m.title,sub:'A mission',
    meta:[kChip(m.enabled?'On':'Off',m.enabled?'ok':'')],on:()=>madeOpenMission(m)}));
  (b.schedules||[]).forEach(t=>rows.push({lead:kMark('clock',o.tint||'#2563eb','sm'),title:t.title,sub:'A schedule, '+t.words,
    meta:[kChip(t.enabled?'On':'Paused',t.enabled?'ok':'')],on:()=>openApp('tasks')}));
  return rows;
}
