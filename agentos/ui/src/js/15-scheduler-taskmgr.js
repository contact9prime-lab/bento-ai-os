/* ================= scheduler app ================= */
/* A schedule set up for an app (tasks.app_id) opens that app in App Studio, where
   the same schedule is listed under it. */
function taskOpenApp(id){
  if(typeof STUDIO!=='undefined')STUDIO.sel=id;
  openApp('studio');refreshApp('studio');
}
async function toggleTask(id,en){await fetch('/api/tasks/'+id,{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({enabled:!!en})});refreshApp('tasks');}
async function delTask(id){await fetch('/api/tasks/'+id,{method:'DELETE'});refreshApp('tasks');}

/* ================= task manager app ================= */
function renderTaskMgr(body,w){
  body.innerHTML=`<div class="pad">
    <div class="tmgrid">
      <div class="stat"><div class="lbl">CPU</div><div class="val" id="tm-cpu">–</div><div class="bar"><i id="tm-cpub"></i></div></div>
      <div class="stat"><div class="lbl">Memory</div><div class="val" id="tm-mem">–</div><div class="bar"><i id="tm-memb"></i></div></div>
      <div class="stat"><div class="lbl">Disk (home)</div><div class="val" id="tm-dsk">–</div><div class="bar"><i id="tm-dskb"></i></div></div>
    </div>
    <div class="mut" id="tm-meta">loading…</div>
    <div class="tmsec">Agent</div><div id="tm-agent"></div>
    <div class="tmsec">Windows</div><div id="tm-wins"></div>
    <div class="tmsec">Top processes</div>
    <table class="plist"><thead><tr><th>PID</th><th>Name</th><th class="r">CPU %</th><th class="r">Mem %</th></tr></thead><tbody id="tm-procs"></tbody></table>
  </div>`;
  const poll=async()=>{
    if(!document.getElementById('tm-cpu'))return;
    try{
      const r=await fetch('/api/system');const d=await r.json();
      if(!document.getElementById('tm-cpu'))return;
      const memPct=d.mem.total_kb?100*d.mem.used_kb/d.mem.total_kb:0;
      const dskPct=d.disk.total?100*d.disk.used/d.disk.total:0;
      $('#tm-cpu').textContent=d.cpu.toFixed(0)+'%';
      $('#tm-mem').innerHTML=memPct.toFixed(0)+'% <small>'+fmtBytes(d.mem.used_kb*1024)+' / '+fmtBytes(d.mem.total_kb*1024)+'</small>';
      $('#tm-dsk').innerHTML=dskPct.toFixed(0)+'% <small>'+fmtBytes(d.disk.used)+' / '+fmtBytes(d.disk.total)+'</small>';
      const set=(id,p)=>{const b=$(id);b.style.width=Math.min(p,100)+'%';b.classList.toggle('hot',p>85)};
      set('#tm-cpub',d.cpu);set('#tm-memb',memPct);set('#tm-dskb',dskPct);
      const up=d.uptime,dd=Math.floor(up/86400),hh=Math.floor(up%86400/3600),mm=Math.floor(up%3600/60);
      $('#tm-meta').textContent=`${d.cores} cores · load ${d.load.map(x=>x.toFixed(2)).join(' ')} · up ${dd?dd+'d ':''}${hh}h ${mm}m`;
      $('#tm-procs').innerHTML=d.procs.map(p=>`<tr><td>${p.pid}</td><td class="n">${esc(p.name)}</td><td class="r">${p.cpu.toFixed(1)}</td><td class="r">${p.mem.toFixed(1)}</td></tr>`).join('');
    }catch(e){}
    const ag=$('#tm-agent');
    if(ag)ag.innerHTML=running
      ?`<div class="item"><div class="grow">agent turn in progress<div class="sub">the model is working in Agent Chat</div></div><button class="endbtn" onclick="ws&&ws.send(JSON.stringify({type:'abort'}))">End turn</button></div>`
      :'<p class="mut">idle — no turn running</p>';
    const wl=$('#tm-wins');
    if(wl){wl.innerHTML='';
      WM.wins.forEach(o=>{
        const row=document.createElement('div');row.className='item';
        // "sleeping" is worth saying out loud: it is why a background app's numbers
        // are not moving, and it is the reason ten open apps still feel like one.
        const state=o.min?'minimized':o.max?'maximized':'windowed';
        row.innerHTML=`${appIcon(o.id,26)}<div class="grow">${esc(o.app.title)}<div class="sub">${state}${
          o._awake===false?' · <b>sleeping</b> — no background work':''}</div></div>`;
        const b=document.createElement('button');b.className='endbtn';b.textContent='End task';
        b.onclick=()=>{closeWin(o)};
        row.appendChild(b);wl.appendChild(row);
      });
      if(!WM.wins.size)wl.innerHTML='<p class="mut">no open windows</p>';
    }
  };
  stopWinTicks(w);
  winTick(w,poll,2000,{key:'poll'});   // stops when the window is minimised or on another desktop
}

