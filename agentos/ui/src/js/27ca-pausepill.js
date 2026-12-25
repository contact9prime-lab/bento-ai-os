/* ================= Agents are paused: said on the desktop even with Oversight closed =================
   A small bar of its own under the menu bar, with Resume on it (47-oversight.css).
   Fed by the socket's event, by the app when it is open, and by /api/platform at start
   when the server puts `agents_paused` there (loadPlatform calls ovPausedSet). No poll. */
function ovPausedSet(p){
  OVERSIGHT.paused=p?(typeof p==='object'?p:(OVERSIGHT.paused||{on:true})):null;
  ovPill();
}
function ovPill(){
  let el=document.getElementById('ov-paused');
  if(!OVERSIGHT.paused){if(el)el.remove();return}
  if(el)return;
  el=document.createElement('div');el.id='ov-paused';el.setAttribute('role','status');
  const open=document.createElement('button');open.type='button';open.className='ovp-open';
  open.appendChild(kIc('k_pause'));
  const t=document.createElement('span');t.textContent='Agents are paused';open.appendChild(t);
  open.onclick=()=>{OVERSIGHT.tab='overview';openApp('oversight');ovPaint()};
  const go=document.createElement('button');go.type='button';go.className='ovp-go';go.textContent='Resume';
  go.onclick=()=>ovResume();
  el.appendChild(open);el.appendChild(go);document.body.appendChild(el);
}
async function ovResume(){
  if(OVERSIGHT.busy)return;
  OVERSIGHT.busy='resume';ovPaint();
  try{
    let d=OVERSIGHT.d;
    if(!d||!d.paused)d=await ovApi('/api/oversight');        /* the pill may be all that is open */
    const p=d.paused;
    if(!p)ovPausedSet(null);
    else if(p.scope==='machine'&&!d.can_machine)toast('Only an admin can resume every account’s agents.',{kind:'warn'});
    else{
      const r=await ovApi('/api/oversight/pause','PUT',{on:false,machine:p.scope==='machine'});
      ovPausedSet(r.paused||null);
      toast(r.paused?'Your own agents are still paused.':'Agents are running again.',{kind:r.paused?'warn':'ok'});
    }
  }catch(e){toast(e.message||String(e),{kind:'err'})}
  OVERSIGHT.busy='';await ovLoad();
}
