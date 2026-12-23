/* ================= Missions, History (agentos/runlog.py) =================
   "I can't find the runs of the schedules in the mission." So one list: everything that ran on its
   own, newest first, each saying what started it, how it went and how long it took, with the door to
   what it produced (the Run inspector for a mission, the conversation for a scheduled prompt).

   The rows are /api/missions/history, one computation (runlog.history) that `bento job history`
   prints too. Runs on a schedule or a mission opens this filtered to that one (JOBS.hist).
   Built from the kit: text nodes only, no class but the kit's.
   Faces. GUI and SUI are this page; TUI is `bento job history`. */
function jobHistoryFor(f){
  if(typeof JOBS==='undefined')return;
  JOBS.hist=f||null;JOBS.histShow='all';JOBS.tab='history';
  openApp('jobs');refreshApp('jobs');
}
function jobHistWhen(ts){
  if(!ts)return '';
  const d=new Date(ts*1000),day=x=>x.toDateString(),now=new Date(),tm=new Date(now.getTime()+864e5),ye=new Date(now.getTime()-864e5);
  const at=d.toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
  return (day(d)===day(now)?'today':day(d)===day(tm)?'tomorrow':day(d)===day(ye)?'yesterday':d.toLocaleDateString([],{weekday:'short',day:'numeric',month:'short'}))+' '+at;
}
function jobHistTook(s){
  if(s==null)return '';
  if(s<60)return s+' s';
  if(s<3600)return Math.round(s/60)+' min';
  return (s/3600).toFixed(1)+' h';
}
var JOB_HIST_WORD={running:'Running',ok:'Done',partial:'Partly done',failed:'Failed',waiting:'Waiting for you',stopped:'Stopped',skipped:'Skipped'};
var JOB_HIST_TONE={running:'acc',ok:'ok',partial:'warn',failed:'err',waiting:'warn'};
function jobHistChip(status){return kChip(JOB_HIST_WORD[status]||status||'?',JOB_HIST_TONE[status],true)}
/* the doors out of one run: what it was, taken apart on the Stage, and as a file for an AI */
function jobHistDoors(r){
  const trace=r.run_id?'/api/trace/run/'+encodeURIComponent(r.run_id):r.conversation_id?'/api/trace/conversation/'+encodeURIComponent(r.conversation_id):'';
  return [r.status==='running'&&r.run_id?kBtn('Stop',()=>cancelRun(r.run_id),{size:'sm',kind:'danger'}):null,
    r.run_id?kBtn('Open run',()=>fgWatch(r.run_id),{size:'sm'})
      :r.conversation_id?kBtn('Open in Chat',()=>{openApp('chat');setTimeout(()=>openConv(r.conversation_id),150)},{size:'sm'}):null,
    r.app_name?kBtn('Open app',()=>taskOpenApp(r.app_id),{size:'sm'}):null,
    r.run_id?kBtn('X-ray',()=>stageXray({run:r.run_id},'X-ray \u00b7 '+r.title),{size:'sm',kind:'quiet',title:'Take this run apart on the Stage'})
      :r.conversation_id?kBtn('X-ray',()=>stageXray({conversation:r.conversation_id},'X-ray \u00b7 '+r.title),{size:'sm',kind:'quiet',title:'Take this run apart on the Stage'}):null,
    trace?kBtn('JSON',null,{size:'sm',kind:'quiet',href:trace,title:'What this run did, as a file to read or hand to an AI'}):null].filter(Boolean);
}
function jobHistFacts(r){
  return [jobHistWhen(r.started_at),r.seconds!=null&&r.status!=='skipped'?'took '+jobHistTook(r.seconds):'',r.started_by,
    r.kind==='prompt'?(r.app_name?'for '+r.app_name:'a scheduled prompt'):'',r.tokens?r.tokens.toLocaleString()+' tokens':''].filter(Boolean).join(', ');
}
/* a mission's card title, not its id, when this window knows it */
function jobHistTitle(r){const j=(JOBS.installed||[]).find(x=>x.name===(r.mission||r.title));return (j&&j.title)||r.title}
function jobHistRow(r){
  return kCard({title:jobHistTitle(r),sub:jobHistFacts(r),side:jobHistChip(r.status)},r.said?kText(r.said):null,kBar({},jobHistDoors(r)));
}
async function renderJobHistory(body){
  const f=JOBS.hist||{},q=new URLSearchParams(),seq=++JOBS.seq;
  if(f.task_id)q.set('task',f.task_id);if(f.mission)q.set('mission',f.mission);
  if(!body.querySelector(':scope > .k'))jobPaint(body,jobTop(),kText('Reading\u2026'));
  let d;
  try{const all=[apiJSON('/api/missions/history'+(q.toString()?'?'+q:''))];if(!JOBS.installed.length)all.push(jobsLoad());d=(await Promise.all(all))[0]}
  catch(e){if(seq===JOBS.seq)jobPaint(body,jobTop(),kNote(e.message||String(e),'err'));return}
  if(seq!==JOBS.seq||JOBS.tab!=='history')return;
  const show=JOBS.histShow||'all',c=d.counts||{};
  const rows=(d.runs||[]).filter(r=>show==='all'||(show==='scheduled'&&r.scheduled)||(show==='failed'&&r.status==='failed')||(show==='prompts'&&r.kind==='prompt'));
  const one=(d.filter||{}).title;
  jobPaint(body,jobTop(),
    kSec({title:one?'Runs of '+one:'',sub:'',actions:one?[kBtn('Show every run',()=>{JOBS.hist=null;renderJobHistory(body)},{size:'sm'})]:null},
      kSeg([{value:'all',label:'All'},{value:'scheduled',label:'On a schedule'},{value:'prompts',label:'Your agent'},{value:'failed',label:'Failed'+(c.failed?' '+c.failed:'')}],show,
        v=>{JOBS.histShow=v;renderJobHistory(body)})),
    rows.length?kStack(rows.map(jobHistRow)):kEmpty({icon:'clock',title:one?'It hasn\u2019t run yet':show==='all'?'Nothing has run on its own yet':'Nothing here',
      body:'A mission you switch on, or a prompt you schedule, shows here each time it runs.'}));
}
