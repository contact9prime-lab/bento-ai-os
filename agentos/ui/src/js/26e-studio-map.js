/* ---------------- App Studio → Map: everything an app reaches -----------------------------
   Asked for as "in the app builder can I see the complete map of what are the things it calls".
   The app is in the middle; around it are the kinds of thing it reaches (Bento tools, AI,
   connected services, its data, what runs on a schedule, what it offers your agent, where it was
   built, and anything the ledger saw that the source no longer names). Tap a kind to go in, tap a
   thing for what it is, whether it may, how often it did in the last 30 days, and the door that
   changes it. The answer is the server's (appmap.py, /api/apps/{id}/map), drawn by the same map as
   Agents and Devices (24s-zmap.js), so nothing is decided here. */
var STMAP_GLYPH={tool:'⚙',ai:'✦',agent:'☺',mcp:'⧉',data:'▤',db:'▦',schedule:'◷',service:'⇄',chat:'✎',seen:'≡'};
var STMAP_ST={'allowed':'','offered':'','on':'','seen':'','not granted':'off','not made yet':'off','blocked':'off','paused':'off'};

function stmapAgo(t){const s=Math.max(1,Math.round(Date.now()/1000-t));
  return s<60?s+'s':s<3600?Math.round(s/60)+'m':s<86400?Math.round(s/3600)+'h':Math.round(s/86400)+'d'}
function stmapUse(i){
  const run=i.kind==='schedule',out=[];
  if(i.used)out.push(i.used+(run?' runs this week':' uses'));
  if(i.refused)out.push(i.refused+(run?' failed':' refused'));
  if(i.last&&i.kind!=='chat')out.push('last '+stmapAgo(i.last)+' ago');
  return out.join(' · ');
}
function stmapActs(i){
  if(i.kind==='schedule')return `<button class="endbtn" onclick="studioOpenSchedules()">Open in Missions</button>`;
  if(i.kind==='chat')return `<button class="endbtn" onclick="openApp('chat');setTimeout(()=>openConv('${jsq(i.conversation_id||'')}'),300)">Open the chat</button>`;
  if(i.kind==='mcp'&&!i.connected)return `<button class="endbtn" onclick="openApp('mcp')">MCP servers</button><button class="endbtn" onclick="studioTab('perms')">Permissions</button>`;
  if(i.kind==='db')return `<button class="endbtn" onclick="studioTab('perms')">Permissions</button>`;
  if(i.kind==='service')return '';
  return `<button class="endbtn" onclick="studioTab('perms')">Permissions</button><button class="endbtn" onclick="openApp('permissions')">Ledger</button>`;
}
function stmapTree(d){
  const c=d.counts||{},a=d.app||{};
  const node=i=>({id:i.id,label:i.label,kind:'stmap '+i.kind,st:STMAP_ST[i.state]||'',glyph:STMAP_GLYPH[i.kind]||'•',
    kindWord:i.state,sub:stmapUse(i)||i.why,
    detail:()=>`<div class="zm-rows"><div>${esc(i.why||'')}</div>
      <div><span class="ag-k">Now</span>${esc(i.state)}</div>
      ${stmapUse(i)?`<div><span class="ag-k">Last ${esc(String(d.days||30))} days</span>${esc(stmapUse(i))}</div>`:''}
      ${i.kind==='mcp'&&(i.tools||[]).length?`<div><span class="ag-k">Tools</span>${i.tools.map(t=>`<span class="brainchip">${esc(t)}</span>`).join(' ')}</div>`:''}
      ${i.kind==='data'&&(i.keys||[]).length?`<div><span class="ag-k">Keys</span>${i.keys.map(t=>`<span class="brainchip">${esc(t)}</span>`).join(' ')}</div>`:''}
      <div class="zm-acts">${stmapActs(i)}</div></div>`});
  return {id:'app',label:a.name||'This app',kind:'lead',kindWord:'app',big:true,glyph:a.icon||'▣',
    sub:(c.things||0)+' things it reaches'+(c.not_granted?' · '+c.not_granted+' not granted':''),
    detail:()=>`<div class="zm-rows"><div>${esc(String(c.used||0))} uses and ${esc(String(c.refused||0))} refused in the last ${esc(String(d.days||30))} days.</div>
      <div><span class="ag-k">Permissions</span>${esc({none:'not scanned yet',proposed:'waiting for your approval',approved:'approved'}[d.status]||d.status||'')}</div>
      <div class="zm-acts"><button class="endbtn" onclick="studioTab('perms')">Permissions</button><button class="endbtn" onclick="studioTab('sched')">Schedules</button></div></div>`,
    children:(d.groups||[]).map(g=>({id:'g:'+g.id,label:g.label,kind:'group stmapg',glyph:g.glyph,kindWord:'',
      sub:g.words,children:(g.items||[]).map(node)}))};
}
async function studioMap(){
  const box=$('#st-map');if(!box)return;
  if(!STUDIO.sel){box.innerHTML='<p class="mut st-mapempty">Pick or build an app to see everything it reaches: Bento tools, the AI, connected services, its data, what runs on a schedule and where it was built.</p>';return}
  const aid=STUDIO.sel;
  let d;try{d=await apiJSON('/api/apps/'+aid+'/map')}catch(e){box.innerHTML=`<p class="mut st-mapempty">${esc(e.message||'Could not load the map.')}</p>`;return}
  if(STUDIO.sel!==aid||STUDIO.tab!=='map'||!box.isConnected)return;
  if(box.dataset.app!==aid){box.innerHTML='';delete box.dataset.zm;box.dataset.app=aid}
  if(!(d.groups||[]).length){box.innerHTML='<p class="mut st-mapempty">This app reaches nothing outside itself. It only draws its own page.</p>';delete box.dataset.zm;return}
  zmMount(box,stmapTree(d),{label:'What '+(d.app&&d.app.name||'this app')+' reaches'});
}
