/* ================= Models on this computer =================
   Model Manager was an app of its own. Choosing what answers is Agents' (Lead agent, Models) and what is switched on is
   the In use card above, so what was left is here: the models on this disk, getting one, removing one, and the memory
   they take. The three offered are brainsetup.LOCAL's, sized from this machine, never a second list.
   TUI: `bento models`. */
var LOCALM={name:'',pull:'',words:''};
async function localModels(){
  const at=()=>document.querySelector('#s-local-models');if(!at())return;
  const [d,b]=await Promise.all([apiJSON('/api/models/manage').catch(e=>({error:e.message,models:[]})),apiJSON('/api/setup/brain').catch(()=>({}))]);
  const box=at();if(!box)return;const keep=kKeep(box);
  const run=new Set((d.running||[]).map(m=>m.name)),have=d.models||[],pick=b.local||{},gb=n=>n>=1e9?(n/1e9).toFixed(1)+' GB':Math.round(n/1e6)+' MB';
  const inp=kInput({value:LOCALM.name,placeholder:'qwen3.5:4b',label:'The model\u2019s name',on:v=>{LOCALM.name=v},enter:()=>localPull()});
  box.replaceChildren(kInline(
    ...(d.gpu||[]).map(g=>kMeter(g.mem_used_mb/g.mem_total_mb,g.name+': '+(g.mem_used_mb/1024).toFixed(1)+' of '+(g.mem_total_mb/1024).toFixed(0)+' GB in use')),
    have.length?kList(have.map(m=>({lead:kMark('k_server','','sm'),title:m.name,sub:[gb(m.size),m.params].filter(Boolean).join(' \u00b7 '),
      meta:[run.has(m.name)?kChip('In memory','ok'):null,kBtn('Remove',()=>localRemove(m.name),{size:'sm',kind:'quiet'})].filter(Boolean)})))
      :kText(d.error?'Ollama isn\u2019t answering on this computer, so there is nothing to list.':'No models here yet.'),
    pick.model&&pick.fits&&!have.some(m=>m.name===pick.model)?kCard({title:'Get '+pick.model,sub:pick.why},kBar({},kBtn('Download it',()=>localPull(pick.model),{kind:'primary'}))):pick.why&&!pick.fits&&!have.length?kText(pick.why):null,
    kField('Get another, by its name',inp),kBar({},kBtn('Download',()=>localPull()),kBtn('See what there is',null,{href:'https://ollama.com/library',out:true,kind:'quiet'})),
    LOCALM.pull?kText(LOCALM.pull+': '+LOCALM.words):null));
  if(keep)keep(box);
}
async function localPull(name){
  name=(name||LOCALM.name||'').trim();if(!name)return toast('Type a model\u2019s name first',{kind:'warn'});
  try{await apiJSON('/api/models/pull',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({name})})}catch(e){return toast(e.message,{kind:'err'})}
  LOCALM.name='';LOCALM.pull=name;LOCALM.words='starting';localModels();
}
async function localRemove(name){
  if(!await osConfirm('Remove '+name+' from this computer?','You can download it again later.',{danger:true,confirmText:'Remove'}))return;
  await fetch('/api/models/'+encodeURIComponent(name),{method:'DELETE'});loadModels();localModels();
}
/* the download's own events (09-websocket.js) */
function localPullEvent(ev){
  LOCALM.pull=ev.name;LOCALM.words=ev.done?String(ev.status):ev.pct!=null?ev.pct+'%':String(ev.status||'');
  if(ev.done)LOCALM.pull='';localModels();
}
