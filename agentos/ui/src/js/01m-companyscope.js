/* ================= what a page shows of which company =================
   Reported as "if the company is changed the mission is also pointing to the old mission": the desktop changed and a
   window went on showing another company's page. So Missions, Goals and Projects show the open company's things and
   those that belong to none, "All companies" is one press away, and changing company takes a page that belongs to
   another one back to its list. Something of another company that waits for you is still named: hiding it would lose it.
   GUI, SUI and a phone: the same pages. TUI: its lists name the company of each row. `var`: read by later files. */
var COSEE={};
function coHere(name){return !(COLOOK&&COLOOK.many&&COLOOK.name)||!name||name===COLOOK.name}
/* The rows to show, and the switch to go over them (null when the others have nothing here).
   `of` names a row's company, `waits` says it waits for the person. */
function coScope(app,rows,of,waits,paint){
  const others=rows.filter(r=>!coHere(of(r)));
  if(!others.length)return {rows,bar:null};
  const all=COSEE[app]==='all',see=v=>{COSEE[app]=v;paint()};
  const wait=all?[]:others.filter(waits||(()=>false)),names=[...new Set(wait.map(of))];
  return {rows:all?rows:rows.filter(r=>coHere(of(r))),
    bar:kStack(kSeg([{value:'',label:COLOOK.name},{value:'all',label:'All companies'}],all?'all':'',see),
      ...names.map(n=>kList([kRow({lead:kMark('bell','#b45309','sm'),title:n+' waits for you',
        sub:kCount(wait.filter(r=>of(r)===n).length,'thing needs','things need')+' an answer there.',
        meta:[kBtn('Show me',()=>see('all'),{size:'sm'}),kBtn('Open '+n,()=>coOpenNamed(n),{size:'sm'})]})])))};
}
/* On a page that belongs to another company: the way into it. */
function coSwitch(name){return coHere(name)?null:kBtn('Open '+name,()=>coOpenNamed(name),{size:'sm'})}
async function coOpenNamed(name){
  try{const r=await fetch('/api/companies/active',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})});
    const j=await r.json().catch(()=>({}));if(!r.ok)throw new Error(j.error||r.status)}
  catch(e){toast('could not open '+name+': '+(e.message||e),{kind:'err'})}
}
/* Another company came to the front (01l, under its lid). */
function companyWindows(){
  COSEE={};if(typeof atsForget==='function')atsForget();if(typeof csdNews==='function')csdNews(80);       // who @ reaches, and the right side of Chat
  if(typeof gbNews==='function')gbNews(60);      // the Goals scene holds the open company's goals
  // a card that offered this company needn't offer it any more, and offers it again when you leave
  document.querySelectorAll('.approval .aother').forEach(x=>x.hidden=coHere(x.dataset.co));
  const typing=v=>{const a=document.activeElement;return !!(a&&/^(TEXTAREA|INPUT)$/.test(a.tagName)&&a.value&&v&&v.contains(a))};
  const stay=app=>typing(((winsOf(app)||[])[0]||{}).el);
  try{
    const m=JOBS.view==='mission'?((PURSUIT.d||{}).pursuits||[]).find(p=>GMISSION.d&&p.id===GMISSION.d.pid):JOBS.view==='studio'?JOBS.installed.find(j=>j.name===MSTUDIO.sel):null;
    if(m&&!coHere(m.company||'')&&!stay('jobs'))JOBS.view='list';
    if(JOBS.tab==='run')refreshApp('jobs');
  }catch(e){}
  try{if(['one','mind'].includes(GOALS.view)&&GOALS.one&&!coHere(GOALS.one.company_name||'')&&!stay('goals')){GOALS.view='list';GOALS.id='';GOALS.one=null}
    goalPaint()}catch(e){}
  try{if(PROJ.view==='one'&&PROJ.one&&!coHere((PROJ.one.company||{}).name||'')&&!stay('projects')){PROJ.view='list';PROJ.one=null}
    projPaint()}catch(e){}
}
