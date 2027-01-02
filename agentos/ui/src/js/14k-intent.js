/* Start from what you want: one sentence, up to three questions, one card, one yes (intents.py).
   On the kit. The card is the server's reading (/api/intents/preview), and Set it up sends the words and
   the answers back, never the card: the server works it out again (/api/intents/start).
   GUI: setup's first question and Settings, Companies. TUI: `bento intent`. SUI: the same page. */
var INTENT={seq:0};
function intentApi(path,body){return apiJSON(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)})}
/* Does a ready setup fit this sentence? The plan, or null. Never throws: a sentence that fits nothing is ordinary. */
async function intentPeek(text){
  if(String(text||'').trim().length<8)return null;
  try{const d=await intentApi('/api/intents/preview',{text});return d&&d.plan||null}catch(e){return null}
}
function intentFaces(ps){return (ps||[]).map(p=>({src:avatarRecipeSrc(p.look||{})}))}
function intentCard(p,st,redo){
  const qs=(p.questions||[]).map(q=>kField(q.ask,kChoices(q.options.map(o=>({value:o[0],title:o[1]})),st.answers[q.id]||p.answers[q.id],v=>{st.answers[q.id]=v;redo()},150),
    q.heard&&!(q.id in st.touched)?'Chosen from what you said. Tap another to change it.':''));
  const g=p.goal,rooms=(p.departments||[]).map(d=>({name:d.name,tint:d.hex,people:intentFaces(d.people),note:(d.people||[]).map(x=>x.title).join(', ')}));
  const ms=(p.missions||[]).map(m=>({title:m.title,sub:[m.department,m.when].filter(Boolean).join(' \u00b7 '),meta:[kChip('Off')]}));
  const sv=(p.services||[]).map(s=>({lead:kLogo(s.id,s.name,'sm'),title:s.name,sub:s.why+((s.who||[]).length?' \u00b7 for '+s.who.join(', '):''),meta:[s.ready?kChip('Ready','ok'):kChip('Not connected yet')]}));
  const later=[...(p.projects||[]),...(p.apps||[]).map(a=>a.name+': '+a.what)];
  return kStack(
    kSec({title:p.template.label,sub:'\u201c'+p.text+'\u201d'},...qs),
    kSec({title:'Your first goal'},kCard({title:g.title,sub:'Done when: '+g.target},kTodo(g.steps.map(s=>({what:s.title+(s.by==='you'?'':' \u00b7 '+s.by),who:s.by==='you'?'you':''}))))),
    kSec({title:p.company.name,sub:kCount(p.people,'person','people')+' in '+kCount(rooms.length,'department','departments')},kRooms(rooms)),
    kSec({title:'Regular work',sub:'Each one is switched off until you switch it on.'},kList(ms)),
    sv.length?kSec({title:'Services this work runs on',sub:'None is connected by this. You connect each one when you want it.'},kList(sv)):null,
    kFold('Rules everybody in this company works by',{},kLines(p.rules||[])),
    later.length?kFold('Can be built when you want it',{},kLines(later)):null,
    kNote('First result: '+p.first,'ok'),
    kNote(p.lands),
    ...(p.notes||[]).map(n=>kNote(n,p.fits?'':'warn')));
}
/* Draw the questions and the card into `box`. o.back goes back to the sentence; o.done(made) runs after a yes. */
async function intentDraw(box,text,o){
  o=o||{};
  const st={answers:{},touched:{},plan:o.plan||null,busy:false};
  const load=async()=>{
    const seq=++INTENT.seq;let d;
    try{d=await intentApi('/api/intents/preview',{text,template:o.template||'',answers:st.answers})}
    catch(e){if(seq===INTENT.seq)box.replaceChildren(kInline(kNote(e.message,'err'),kBar({},kBtn('Back',o.back,{kind:'quiet'}))));return}
    if(seq!==INTENT.seq)return;
    st.plan=d.plan;paint();
  };
  const redo=()=>{Object.keys(st.answers).forEach(k=>{st.touched[k]=1});load()};
  const go=async b=>{
    if(st.busy)return;st.busy=true;b.disabled=true;let made;
    try{made=await intentApi('/api/intents/start',{text,template:st.plan.template.id,answers:{...st.plan.answers,...st.answers},surface:'gui'})}
    catch(e){st.busy=false;b.disabled=false;return toast(e.message,{kind:'err'})}
    if(o.done)o.done(made);
  };
  const paint=()=>{
    const p=st.plan;
    if(!p){box.replaceChildren(kInline(kNote('No ready setup fits that yet.','warn'),kBar({},kBtn('Back',o.back,{kind:'quiet'}))));return}
    const yes=kBtn('Set it up',()=>go(yes),{kind:'primary',icon:'check'});
    if(!p.fits)yes.disabled=true;
    const keep=box.scrollTop,par=box.closest('.ob-pane,.k-page')||box,at=par.scrollTop;
    box.replaceChildren(kInline(intentCard(p,st,redo),kBar({stay:true},yes,o.back?kBtn('Back',o.back,{kind:'quiet'}):null)));
    box.scrollTop=keep;par.scrollTop=at;
  };
  if(st.plan)paint();else{box.replaceChildren(kInline(kNote('Reading what you said\u2026')));await load()}
}
/* After a yes: the goal that was made, open on its first step. */
function intentLanded(made){
  toast((made.company&&made.company.name||'Your company')+' is set up. Its missions are off until you switch them on.',{kind:'ok'});
  if(made.goal&&made.goal.id&&typeof goalOpen==='function')setTimeout(()=>goalOpen(made.goal.id),350);
}
