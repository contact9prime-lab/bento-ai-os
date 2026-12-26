/* ================= The work window: a thing being made, while it is made =================
   Asked for as "when it builds something it shows as a blueprint in the big picture, that needs to
   drastically improve". A blueprint draws a finished thing. This is the thing on its way: its parts,
   the finished ones solid, the one being made now lit, the rest in outline; what it looks like so far
   beside them; what is happening this minute; and at the end what was made and the next thing to do.

   Everything is read from works.py (/api/work/<id>), which is fed by the worker's own plan and
   events. Closing the window stops nothing: the work carries on, and Home has it.

   On the kit. GUI, SUI and the phone: this. TUI: `bento home` says the same lines. */
var WORKS=WORKS||{next:'',look:{}};

function workOpen(id){
  const had=[...WM.wins.values()].find(w=>w.id==='work'&&w._wid===id);
  if(had){if(had.min)restoreWin(had);focusWin(had);return had}
  WORKS.next=id;return openApp('work',{fresh:true});
}
function renderWork(body,w){
  if(WORKS.next){w._wid=WORKS.next;WORKS.next=''}
  w._root=kRoot(kPage({wide:true},kText('One moment…')));body.replaceChildren(w._root);
  workPaint(w);
  winTick(w,()=>{if(!w._d||w._d.live)workPaint(w)},3000);
}
function workPaintAll(){WM.wins.forEach(w=>{if(w.id==='work'&&w._root)workPaint(w)})}
async function workPaint(w){
  if(w._busy)return;w._busy=true;
  let d=null;
  try{const r=await fetch('/api/work/'+encodeURIComponent(w._wid||''));d=await r.json();if(!r.ok)d={gone:true}}catch(e){w._busy=false;return}
  w._busy=false;w._d=d;
  const t=w.el.querySelector('.tname');if(t&&d.title)t.textContent=d.title;
  const key=JSON.stringify([d.live,d.title,d.parts,d.now,d.lines,d.stage,d.app_id,d.made,d.next&&d.next.key,Math.floor(Date.now()/60000)]);
  if(key===w._key)return;w._key=key;
  const page=kPage({wide:true}),y=w._root.scrollTop;
  if(d.gone)page.append(kHead({say:true,eyebrow:'In progress',title:w._wid?'That one is finished.':'Nothing is being made right now.',sub:'What was made is in its chat and in your apps.',actions:[kBtn('Open Chat',()=>openApp('chat'),{icon:'k_chat'})]}));
  else workDraw(page,d,w);
  w._root.replaceChildren(page);w._root.scrollTop=y;
}
function workWho(){return typeof agentName==='function'?agentName():'Bento'}
function workChat(d){openApp('chat');setTimeout(()=>openConv(d.cid||d.id),300)}
function workStop(d){if(ws&&ws.readyState===1)ws.send(JSON.stringify(d.kind==='build'?{type:'build_abort'}:{type:'abort',conversation_id:d.id}))}
function workDraw(page,d,w){
  const secs=(d.live?Date.now()/1000:d.ended)-d.started,parts=d.parts||[];
  const acts=[];
  if(!d.live&&d.app_id)acts.push(kBtn('Open it',()=>openApp('ua_'+d.app_id),{kind:'primary'}));
  if(d.cid||d.kind==='chat')acts.push(kBtn('Its chat',()=>workChat(d),{icon:'message'}));
  if(d.live)acts.push(kBtn('Stop',()=>workStop(d),{kind:'quiet'}));
  page.append(kHead({tint:d.live?'var(--acc)':d.ok===false?'var(--warn)':'var(--ok)',mark:{icon:d.live?'sparkles':d.ok===false?'k_alert':'check'},
    eyebrow:d.live?'Being made · '+homeFor(secs):d.ok===false?'Stopped after '+homeFor(secs):'Done in '+homeFor(secs),title:d.title,
    sub:d.live?(d.now||'Getting started'):d.ok===false?(d.why||'It didn’t finish.'):parts.some(p=>p.state!=='done')&&parts.length?'It ended with parts still open.':'',actions:acts}));
  if((d.stages||[]).length&&d.live)page.append(kStepper(d.stages,Math.max(0,d.stage)));
  if(!d.live&&d.next)page.append(kSec({title:'Next'},nextCard(d.next)));
  const pic=workLook(d,w),side=[];
  if(parts.length)side.push(kSec({title:'The plan',sub:d.live&&d.done>=d.total?'Every part is made. Giving it a last check.':d.done+' of '+d.total+' parts done'},kMeter(d.done/Math.max(1,d.total),''),kPlan(parts)));
  else if(d.live)side.push(kNote(workWho()+' hasn’t split this into parts. What it’s doing now is below.'));
  const lines=(d.lines||[]).slice(-6);
  if(lines.length&&d.live)side.push(kSec({title:'What’s happening'},kCard({sunk:true},kLines(lines))));
  const made=(d.made||[]).filter(m=>m.kind!=='app');
  if(made.length)side.push(kSec({title:'What was made'},kList(made.map(m=>({lead:kMark(m.kind==='mission'?'k_target':'folder','var(--acc)','sm'),title:m.name||m.path||'',sub:m.path&&m.name!==m.path?m.path:'',
    on:()=>workChat(d)})))));
  page.append(kStage(pic,...side));
  if(d.live)page.append(kText('You can close this. It carries on, and Home shows it when it’s ready.'));
}
/* what it looks like so far: the app itself from its first version on, or the project's page. The
   frame is kept between repaints and only loaded again when something new is in it */
function workLook(d,w){
  const src=d.app_id?'/api/apps/'+encodeURIComponent(d.app_id)+'/page':(d.site||'');
  if(!src)return null;
  const v=src+'|'+(d.app_id?d.live:d.done+':'+d.live);
  if(w._look&&w._lookV===v)return w._look;
  w._lookV=v;
  return w._look=kFrame(src,d.title,{height:520,title:'What it looks like so far'});
}

/* ---- in the chat it is being made in: the same plan, small, above the message box ---- */
function workBar(){
  const q=document.getElementById('queue');if(!q||!q.parentNode)return;
  let box=document.getElementById('workbar');
  const w=((HOME.d||{}).working||[]).find(x=>x.total&&(x.cid||x.id)===currentConv);
  if(!w){if(box)box.remove();return}
  if(!box){box=kEl('div');box.id='workbar';q.parentNode.insertBefore(box,q)}
  const key=JSON.stringify([w.id,w.done,w.total,w.now]);if(box.dataset.k===key)return;box.dataset.k=key;
  box.replaceChildren(kInline(homeWork(w)));
}

/* It's ready, said once and wherever you are: not when you're looking at it already. */
function workEnded(ev){
  if(!(ev.made&&ev.made.length)&&!ev.app_id&&!(ev.total>1)&&ev.seconds<180)return;
  const here=(ev.cid||ev.id)===currentConv&&!document.hidden&&[...document.querySelectorAll('.win.active #msgs, .win.active #feed')].length;
  if(here||(typeof studioHere==='function'&&ev.kind==='build'&&document.querySelector('.win.active #st-build')))return;
  const name=((ev.made||[]).find(m=>m&&m.name)||{}).name||ev.title||'';
  toast(ev.ok===false?(name?'“'+name+'” stopped before it was finished.':'That stopped before it was finished.'):(name?name+' is ready.':'That’s ready.'),
    {label:'See it',go:()=>ev.ok!==false&&ev.app_id?openApp('ua_'+ev.app_id):workOpen(ev.id),kind:ev.ok===false?'warn':'ok',ms:9000,key:'work:'+ev.id});
}
