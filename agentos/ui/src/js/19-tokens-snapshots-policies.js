/* ================= snapshots app ================= */
async function renderSnapshots(body){
  const d=await (await fetch('/api/snapshots')).json();
  const snaps=d.snapshots||[];
  const items=snaps.map(s=>`<div class="item" data-f="${esc(s.label||('Snapshot '+s.id))}">
      <div class="grow"><b>${esc(s.label||('Snapshot '+s.id))}</b>
        <div class="sub">${new Date((s.created_at||s.id)*1000).toLocaleString()}${s.has_source?' · includes source':''}</div></div>
      <button class="endbtn" onclick="snapRestore('${jsq(s.id)}')">↩ Restore</button>
      <button onclick="snapDel('${jsq(s.id)}')">✕</button></div>`).join('');
  const pb=panelShell(body,{
    title:'Snapshots',
    sub:`${snaps.length} restore point${snaps.length===1?'':'s'}`,
    search:{id:'snap-q',placeholder:'Search snapshots…'},
  });
  pb.innerHTML=`
    <div class="row"><input id="snap-label" placeholder="label (e.g. before WhatsApp experiment)">
      <button class="pact" style="flex:0 0 130px" onclick="snapCreate()">Snapshot now</button></div>
    <p class="mut" style="margin:8px 0 14px">A snapshot saves your settings, data (apps, widgets, memory), and the OS source code. Restoring rolls everything back and restarts.</p>
    ${items||emptyBox('No snapshots yet','Take one before risky changes — especially before letting the agent modify its own code.','','snapshots','Take a snapshot now and explain what it protects.')}`;
}
async function snapCreate(){
  const label=$('#snap-label').value.trim();
  try{await apiJSON('/api/snapshots',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({label})})}
  catch(e){return toast(e.message||String(e),{kind:'err'})}
  toast('snapshot saved');refreshApp('snapshots');
}
async function snapRestore(id){
  if(!await osConfirm('Restore this snapshot?','Current config, data, and source will be replaced and Bento will restart.',{danger:true,confirmText:'Restore'}))return;
  await fetch('/api/snapshots/'+id+'/restore',{method:'POST'});
  toast('↩ restoring — reconnecting…');
}
async function snapDel(id){await fetch('/api/snapshots/'+id,{method:'DELETE'});refreshApp('snapshots')}
