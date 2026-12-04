/* ================= Settings → System → Backup (agentos/backup.py) =================
   One encrypted file with the whole machine, to keep safe or carry to another one.
   Making one is a download; restoring is two steps, because a running server must not
   have its home swapped from under it: the file is uploaded and CHECKED in full (the
   server unpacks it into a staging folder), and only then does "Restart and restore"
   restart Bento, which swaps it in before anything opens the home.
   Faces: GUI and SUI are this page. The TUI is `bento backup` / `bento restore`, which
   need no server at all. A remote browser can make a backup (it is sealed with the
   passphrase) but cannot restore: that replaces the whole machine, so it is started at
   the machine itself, and the row says so instead of offering a button that refuses. */
function bkSize(n){n=+n||0;return n>=1e9?(n/1e9).toFixed(1)+' GB':n>=1e6?(n/1e6).toFixed(1)+' MB':n>=1e3?Math.round(n/1e3)+' KB':n+' bytes'}
async function paintBackup(){
  const mk=document.getElementById('bk-make'),rs=document.getElementById('bk-restore');if(!mk||!rs)return;
  let d;
  try{d=await apiJSON('/api/backup')}catch(e){mk.innerHTML=rs.innerHTML=`<span class="mut">${esc(e.message)}</span>`;return}
  BACKUP.info=d;
  backupOffsite(d.offsite);
  const last=document.getElementById('bk-last');
  if(last&&d.last&&d.last.restored_at){
    const r=d.last;
    last.innerHTML=`<div class="bk-done"><b>Restored from ${esc(r.from_host||'another machine')}</b>
      <span class="mut">${new Date(r.created*1000).toLocaleString()} backup${r.accounts&&r.accounts.length?', accounts: '+esc(r.accounts.join(', ')):''}</span>
      ${r.attention&&r.attention.length?`<ul>${r.attention.map(a=>`<li>${esc(a)}</li>`).join('')}</ul>`:''}
      <button class="endbtn" onclick="backupSeen()">OK</button></div>`;
  }
  backupSchedPaint();
  if(!d.admin){
    mk.innerHTML='<span class="mut">Only an admin can back up this machine, because the file holds every account.</span>';
    rs.innerHTML='<span class="mut">Only an admin can restore over this machine.</span>';return}
  const p=d.plan||{};
  mk.innerHTML=`<div class="bk-box">
    <span class="mut">${p.files||0} files, ${bkSize(p.bytes)}${p.accounts?`, ${p.accounts} account${p.accounts===1?'':'s'}`:''}</span>
    <div class="bk-pws">${secretField('bk-pw','Passphrase')}${secretField('bk-pw2','The same again')}</div>
    ${p.workspace?`<label class="bk-ws"><input type="checkbox" id="bk-ws" checked> Include your workspace <code>${esc(p.workspace)}</code> (${bkSize(p.workspace_bytes)})</label>`:''}
    <div><button class="endbtn" onclick="backupMake(this)">Download backup</button> <span class="mut" id="bk-make-msg">At least ${d.min} characters. Nothing else opens it.</span></div></div>`;
  if(!d.local){
    rs.innerHTML='<span class="mut">A restore replaces this whole machine, so start it on the machine itself, or with <code>bento restore</code>.</span>';return}
  if(d.pending&&d.pending.staging){
    rs.innerHTML=`<div class="bk-box"><span>A backup from <b>${esc(d.pending.host||'another machine')}</b> is checked and ready.</span>
      <div><button class="endbtn" onclick="backupApply(this)">Restart and restore</button>
      <button class="endbtn" onclick="backupCancel()">Cancel</button></div></div>`;return}
  rs.innerHTML=`<div class="bk-box">
    <input type="file" id="bk-file" accept=".bento">
    <div class="bk-pws">${secretField('bk-rpw','Its passphrase')}</div>
    <div><button class="endbtn" onclick="backupCheck(this)">Check it</button> <span class="mut" id="bk-check-msg"></span></div>
    <div id="bk-out"></div></div>`;
}
var BACKUP=BACKUP||{info:null};
/* Is a copy kept anywhere else (offsite.py)? A backup on this disk is lost with it, and one that
   ransomware can reach is locked with everything else. The line and its doors: a cloud standby,
   a bucket (Put Bento in the cloud), or a file downloaded to another disk. */
function backupOffsite(o){
  const el=document.getElementById('bk-offsite');if(!el)return;
  if(!o){el.hidden=true;return}
  const icon={ok:'✓',warn:'!',bad:'⚠'}[o.level]||'·';
  const go={standby:'sb-box',cloud:'cd-box',backup:'bk-make'};
  el.hidden=false;el.className='bk-offsite '+(o.level||'');
  el.innerHTML=`<div class="bk-off-line"><b aria-hidden="true">${icon}</b> <span>${esc(o.line||'')}</span></div>
    ${o.level!=='ok'&&(o.doors||[]).length?`<div class="bk-off-doors">${o.doors.map(x=>
      `<button class="endbtn" data-go="${esc(go[x.id]||'')}" title="${esc(x.why)}">${esc(x.label)}</button>`).join('')}</div>`:''}`;
  el.querySelectorAll('[data-go]').forEach(b=>b.onclick=()=>{
    const t=document.getElementById(b.dataset.go);if(!t)return;
    if(typeof setSubReveal==='function')setSubReveal(t);
    t.scrollIntoView({block:'center',behavior:'smooth'});
    const f=t.querySelector('input,button');if(f)f.focus({preventScroll:true})});
}
async function backupMake(btn){
  const pw=document.getElementById('bk-pw').value,pw2=document.getElementById('bk-pw2').value,msg=document.getElementById('bk-make-msg');
  const min=(BACKUP.info&&BACKUP.info.min)||8;
  if(pw.length<min)return toast(`Choose a passphrase of at least ${min} characters`,{kind:'warn'});
  if(pw!==pw2)return toast('The two passphrases are different',{kind:'warn'});
  const ws=document.getElementById('bk-ws');
  btn.disabled=true;btn.textContent='Making it…';if(msg)msg.textContent='this can take a while for a big workspace';
  try{
    const r=await fetch('/api/backup',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({passphrase:pw,workspace:ws?ws.checked:true})});
    if(!r.ok){const e=await r.json().catch(()=>({}));throw new Error(e.error||'HTTP '+r.status)}
    const cd=r.headers.get('content-disposition')||'',m=cd.match(/filename="?([^";]+)"?/);
    const blob=await r.blob(),a=document.createElement('a');
    a.href=URL.createObjectURL(blob);a.download=m?m[1]:'bento-backup.bento';document.body.appendChild(a);a.click();
    setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},4000);
    document.getElementById('bk-pw').value=document.getElementById('bk-pw2').value='';
    toast(`Backup saved (${bkSize(blob.size)}). Keep the passphrase somewhere safe: nothing else opens it.`);
    if(msg)msg.textContent='';
  }catch(e){toast('No backup was made: '+e.message,{kind:'err'});if(msg)msg.textContent=''}
  finally{btn.disabled=false;btn.textContent='Download backup'}
}
async function backupCheck(btn){
  const f=document.getElementById('bk-file'),pw=document.getElementById('bk-rpw').value,out=document.getElementById('bk-out');
  if(!f||!f.files||!f.files[0])return toast('Choose the .bento file first',{kind:'warn'});
  if(!pw)return toast('Type the passphrase it was made with',{kind:'warn'});
  btn.disabled=true;btn.textContent='Checking…';
  try{
    const r=await fetch('/api/restore',{method:'POST',body:f.files[0],
      headers:{'Content-Type':'application/octet-stream','X-Bento-Passphrase':encodeURIComponent(pw)}});
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.error||'HTTP '+r.status);
    out.innerHTML=`<div class="bk-done"><b>It checks out.</b> ${d.files} files${d.accounts&&d.accounts.length?', accounts: '+esc(d.accounts.join(', ')):''}.
      ${d.attention&&d.attention.length?`<ul>${d.attention.map(a=>`<li>${esc(a)}</li>`).join('')}</ul>`:''}</div>`;
    paintBackup();
  }catch(e){out.innerHTML=`<p class="bk-bad">${esc(e.message)}</p>`}
  finally{btn.disabled=false;btn.textContent='Check it'}
}
async function backupApply(btn){
  if(!await osConfirm('Restore this backup?','Bento restarts and swaps it in. What is here now is kept aside, not deleted.',{confirmText:'Restart and restore'}))return;
  btn.disabled=true;btn.textContent='Restarting…';
  try{
    const r=await fetch('/api/restore/apply',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({confirm:true})});
    const d=await r.json().catch(()=>({}));
    if(!r.ok)throw new Error(d.error||'HTTP '+r.status);
  }catch(e){btn.disabled=false;btn.textContent='Restart and restore';return toast('Nothing was restored: '+e.message,{kind:'err'})}
  toast('Restoring. Bento will be back in a moment.');
  // wait for it to go and come back, then load the restored machine
  const t0=Date.now();let gone=false;
  const poll=async()=>{
    try{const r=await fetch('/api/platform',{cache:'no-store'});if(r.ok&&gone)return location.reload()}catch(e){gone=true}
    if(Date.now()-t0>1500)gone=true;
    if(Date.now()-t0<120000)setTimeout(poll,1500);else location.reload();
  };
  setTimeout(poll,2500);
}
async function backupCancel(){
  try{await fetch('/api/restore',{method:'DELETE'})}catch(e){}
  paintBackup();
}
async function backupSeen(){
  try{await fetch('/api/backup/last',{method:'DELETE'})}catch(e){}
  const l=document.getElementById('bk-last');if(l)l.innerHTML='';
}

/* Settings → System → Encrypted at rest: whether the databases are encrypted with this
   machine's key (dbcrypt.py) and whether the disk is (diskcrypt.py). Two lines, each with what
   it covers; read on every paint, never assumed. */
async function paintAtRest(){
  const el=document.getElementById('ar-box');if(!el)return;
  let d;
  try{d=await apiJSON('/api/at-rest')}catch(e){el.textContent=e.message||'could not read it';return}
  const mk=(t,c,txt)=>{const e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e};
  const row=(icon,level,title,line,detail)=>{
    const r=mk('div','ar-row '+level);
    r.append(mk('b','ar-i',icon));
    const t=mk('div','ar-t');t.append(mk('div','ar-h',title),mk('div','ar-l',line));
    if(detail)t.append(mk('div','ar-d mut',detail));
    r.append(t);return r};
  const db=d.db||{},dk=d.disk||{};
  const dbl=db.state==='encrypted'?'ok':'warn';
  const kids=[row(dbl==='ok'?'✓':'!',dbl,'Databases',db.line||'',db.detail||'')];
  const dkl={on:'ok',off:'warn'}[dk.state]||'warn';
  kids.push(row({on:'✓',off:'!'}[dk.state]||'?',dkl,'Disk',dk.line||'',
    dk.state==='off'?'Turn it on in your system’s settings: FileVault on a Mac, LUKS when Linux is installed, BitLocker on Windows.':''));
  el.replaceChildren(...kids);
}

/* Backups on a schedule (agentos/backupsched.py, /api/backup/schedule) and every backup this machine made
   (backup.history). The server decides everything: what is due, what the rolling policy keeps, where a
   backup may go. The passphrase goes in once and lives in the machine's vault; nothing sends it back.
   Every name and path here is shown escaped. TUI: bento backup --schedule | --history | --scheduled. */
var BKS=BKS||{v:null,edit:false,msg:''};
const BKS_EVERY={'6h':'Every 6 hours','12h':'Every 12 hours',daily:'Every day',weekly:'Every week'};
const BKS_DAYS=['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'];
function bksWhen(t){return t?new Date(t*1000).toLocaleString([], {dateStyle:'medium',timeStyle:'short'}):''}
async function backupSchedPaint(){
  const box=document.getElementById('bk-sched'),hist=document.getElementById('bk-hist');if(!box)return;
  let v;
  try{v=await apiJSON('/api/backup/schedule')}
  catch(e){box.innerHTML=`<span class="mut">${esc(e.message||String(e))}</span>`;if(hist)hist.innerHTML='';return}
  BKS.v=v;
  const p=v.policy,st=v.state||{};
  const status=p.on?(v.running||st.running?'Making a backup now…':
      `On. Next: ${esc(bksWhen(v.next_at))}`):'Off.';
  const last=st.last_at?(st.last_ok?`Last: ${esc(bksWhen(st.last_at))}, ${esc((st.last_path||'').split('/').pop())}`
      :`<span class="bks-bad">Last try failed: ${esc(st.last_error||'')}</span>`):'';
  const opt=(o,cur)=>Object.entries(o).map(([k,l])=>`<option value="${esc(k)}" ${k===cur?'selected':''}>${esc(l)}</option>`).join('');
  const num=(id,val,lo,hi)=>`<input type="number" id="${id}" value="${val}" min="${lo}" max="${hi}">`;
  box.innerHTML=`<div class="bk-box bks">
    <div class="bks-top"><label class="psw"><input type="checkbox" id="bks-on" ${p.on?'checked':''}><i></i></label>
      <span><b>${status}</b>${last?`<br><span class="mut">${last}</span>`:''}</span></div>
    <div class="bks-grid">
      <label>How often<select id="bks-every">${opt(BKS_EVERY,p.every)}</select></label>
      <label class="bks-at" ${p.every==='daily'||p.every==='weekly'?'':'hidden'}>At<input type="time" id="bks-at" value="${esc(p.at)}"></label>
      <label class="bks-day" ${p.every==='weekly'?'':'hidden'}>On<select id="bks-day">${BKS_DAYS.map((d,i)=>`<option value="${i}" ${i===p.day?'selected':''}>${d}</option>`).join('')}</select></label>
      <label class="bks-wide">Into this folder<input id="bks-folder" value="${esc(p.folder||'')}" placeholder="${esc(v.default_folder)}"></label>
    </div>
    <div class="bks-keep"><div class="bks-kh">Keep</div>
      <label>${num('bks-last',p.last,1,50)}<span>newest</span></label>
      <label>${num('bks-daily',p.daily,0,60)}<span>days, one a day</span></label>
      <label>${num('bks-weekly',p.weekly,0,52)}<span>weeks, one a week</span></label>
      <label>${num('bks-monthly',p.monthly,0,36)}<span>months, one a month</span></label></div>
    <label class="bk-ws"><input type="checkbox" id="bks-ws" ${p.workspace?'checked':''}> Include your workspace</label>
    ${v.has_passphrase?`<div class="mut">Sealed with the passphrase in this machine’s vault. <button class="linkbtn" onclick="BKS.edit=!BKS.edit;backupSchedPaint()">Change it</button></div>`:''}
    ${!v.has_passphrase||BKS.edit?`<div class="bk-pws">${secretField('bks-pw','Passphrase for scheduled backups')}${secretField('bks-pw2','The same again')}</div>`:''}
    <div class="bks-acts"><button class="pact" onclick="backupSchedSave(this)">Save</button>
      <button class="endbtn" onclick="backupSchedRun(this)" ${v.has_passphrase&&!v.running?'':'disabled'}>Back up now</button>
      <span class="mut" id="bks-msg">${esc(BKS.msg)}</span></div>
    ${v.kept&&v.kept.length?`<div class="mut bks-kept">${v.kept.length} kept in ${esc(v.folder)}</div>`:''}
  </div>`;
  BKS.msg='';
  const ev=document.getElementById('bks-every');
  ev.onchange=()=>{box.querySelector('.bks-at').hidden=!(ev.value==='daily'||ev.value==='weekly');box.querySelector('.bks-day').hidden=ev.value!=='weekly'};
  if(hist){
    const rows=v.history||[];
    hist.innerHTML=rows.length?`<div class="bks-hist">${rows.slice(0,12).map(e=>`<div class="bks-h">
        <span class="mut">${esc(bksWhen(e.at))}</span><span>${esc(e.words)}</span><span class="mut">${esc(bkSize(e.size))}</span>
        <span class="bks-path mut" title="${esc(e.path||'')}">${e.kept?esc((e.path||'').split('/').pop()):e.why==='download'?'downloaded':'no longer there'}</span></div>`).join('')}</div>`
      :'<span class="mut">No backups made on this machine yet.</span>';
  }
}
async function backupSchedSave(btn){
  const g=id=>document.getElementById(id),msg=g('bks-msg');
  const body={on:g('bks-on').checked,every:g('bks-every').value,at:g('bks-at').value,day:+g('bks-day').value,
    folder:g('bks-folder').value.trim(),workspace:g('bks-ws').checked,
    last:+g('bks-last').value,daily:+g('bks-daily').value,weekly:+g('bks-weekly').value,monthly:+g('bks-monthly').value};
  const pw=g('bks-pw');
  if(pw&&pw.value){
    if(pw.value!==g('bks-pw2').value){msg.textContent='The two passphrases differ.';return}
    body.passphrase_new=pw.value;
  }
  btn.disabled=true;
  try{await apiJSON('/api/backup/schedule',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    BKS.edit=false;BKS.msg='Saved.';toast(body.on?'Scheduled backups are on.':'Saved.',{kind:'ok'});backupSchedPaint()}
  catch(e){msg.textContent=e.message||String(e);btn.disabled=false}
}
async function backupSchedRun(btn){
  btn.disabled=true;
  try{await apiJSON('/api/backup/schedule/run',{method:'POST'});BKS.msg='Making a backup in its own process…';backupSchedPaint()}
  catch(e){toast(e.message||String(e),{kind:'err'});btn.disabled=false}
}
