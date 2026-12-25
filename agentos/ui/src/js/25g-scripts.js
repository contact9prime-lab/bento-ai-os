/* ================= Scripts your agents keep (agentos/scripts.py) =================
   Asked for as "store them under proper head … and take approval from the user on the script unless the script is
   changed". The Files app lists them under their headings, and one opens on what it does, what it takes, what changed
   since your yes, and the code itself. Approving sends back the exact text on the screen, so a script that changed
   while it was being read is shown again first. One whose inputs matter (it deletes, installs, runs other programs…)
   is approved on its card, with the inputs in view. TUI: `bento scripts`. Phone: the same rows and sheet. */
var SCRIPT_CHIP={approved:['Approved','ok'],changed:['Changed, asks again','warn'],new:['Asks first',''],missing:['File is gone','err']};
function scriptChip(s){const c=SCRIPT_CHIP[s.state]||SCRIPT_CHIP.new;return kChip(c[0],c[1])}
function scriptRow(s){
  return {lead:kMark('terminal','','sm'),title:s.name,sub:s.about||'',meta:[scriptChip(s)],on:()=>scriptOpen(s.name)};
}
/* the section, or null when nothing is kept: an empty shelf is one more thing to read */
function scriptsSec(list){
  if(!list.length)return null;
  const heads=[...new Set(list.map(s=>s.heading))],n=list.filter(s=>s.state!=='approved'&&s.state!=='missing').length;
  return kSec({title:'Scripts',sub:n?(n===1?'One asks':kNumWord(n)+' ask')+' you before running. You say yes to a script once, until it changes.':'You said yes to these. One asks again if it changes.'},
    heads.map(h=>kStack(heads.length>1?kText(h,true):null,kList(list.filter(s=>s.heading===h).map(scriptRow)))));
}
async function scriptApi(path,o){
  const r=await fetch('/api/scripts/'+path,o),d=await r.json().catch(()=>({}));
  if(!r.ok)throw Object.assign(new Error(d.error||'That didn\u2019t work.'),{status:r.status});
  return d;
}
function scriptWhen(s){
  if(!s.runs)return 'It hasn\u2019t run yet.';
  return 'Ran '+(s.runs===1?'once':s.runs+' times')+', last '+fileWhen(s.last_run).replace(/^[A-Z]/,c=>c.toLowerCase())+(s.last_ok?'.':', and it failed.');
}
async function scriptOpen(name){
  let s;try{s=await scriptApi(encodeURIComponent(name))}catch(e){return toast(e.message,{kind:'err'})}
  const at=encodeURIComponent(s.name),redraw=()=>refreshApp('files');
  const act=(label,fn,o)=>kBtn(label,async()=>{try{await fn();sh.close();redraw()}catch(e){toast(e.message,{kind:'err'});if(e.status===409&&!s.bound.length){sh.close();scriptOpen(name)}}},o);
  const binds=(s.bound||[]).length,yes=s.state==='approved',gone=s.state==='missing';
  const btns=[act('Delete',async()=>{if(!await osConfirm('Delete '+s.name+'?','The file goes, and so does your yes.',{confirmText:'Delete',danger:true}))return;await scriptApi(at,{method:'DELETE'});toast('Deleted '+s.name)},{kind:'quiet'}),
    yes?act('Take back your yes',async()=>{await scriptApi(at+'/take-back',{method:'POST'});toast('It asks you again from now on',{kind:'ok'})}):null,
    !yes&&!gone&&!binds?act('Approve this script',async()=>{await scriptApi(at+'/approve',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({text:s.text})});toast('Approved until it changes',{kind:'ok'})},{kind:'primary'}):null].filter(Boolean);
  const sh=kSheet({title:s.name,sub:s.heading+' \u00b7 '+scriptWhen(s),actions:btns},
    s.about?kText(s.about):null,
    kBar({},scriptChip(s),(s.does||[]).map(d=>kChip('It '+d))),
    gone?kNote('The file isn\u2019t in the scripts folder any more. Ask for it again, or delete it here.','warn'):null,
    binds&&!yes&&!gone?kNote('You say yes to this one when it runs, with the inputs in front of you.'):null,
    s.changed?kField('What changed since your yes',kCode(s.changed)):null,
    (s.inputs||[]).length?kField('What it takes',kList(s.inputs.map(i=>({title:i.name,sub:[i.about,i.kind,i.default?'normally '+i.default:''].filter(Boolean).join(' \u00b7 ')})))):null,
    gone?null:s.changed||yes?kFold('The code, '+kCount(s.lines,'line','lines'),{},kCode(s.text)):kField('The code',kCode(s.text)));
}
