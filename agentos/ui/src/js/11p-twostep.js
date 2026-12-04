/* ================= Two-step sign-in: set up, reminded, and asked of a quiet phone =================
   The server decides everything (agentos/totp.py, /api/totp*): this page shows the QR code once, asks
   for the first code to prove the app has it, shows the backup codes once, and reminds a person who has
   not set it up, at most once a week ("Later"). The card lives in Settings → System → Remote access,
   and the Users app's own row opens the same sheet.

   Everything shown is built from text nodes or escaped, and the secret is never kept in a variable
   past the sheet. GUI: this. TUI: `bento user totp`. SUI: the same page. State is `var`: 23-syssettings.js
   and 23a-users.js call in. */
var TWOSTEP={st:null};

async function twoStepLoad(){
  try{TWOSTEP.st=await apiJSON('/api/totp')}catch(e){TWOSTEP.st=null}
  return TWOSTEP.st;
}
function twoStepCardHTML(){
  const st=TWOSTEP.st;if(!st||!st.can)return '';
  const hrs=st.phone_hours|0;
  const H=[[0,'Never'],[1,'1 hour'],[4,'4 hours'],[12,'12 hours'],[24,'1 day'],[72,'3 days'],[168,'1 week']];
  return `<div class="provbox" id="ts-card">
    <div class="ptitle">Two-step sign-in
      <span class="rm-pill ${st.on?'on':''}">${st.on?'ON':'off'}</span></div>
    <p class="mut" style="margin-top:8px;line-height:1.6">${st.on
      ?`Signing in also asks for a code from your authenticator app. ${st.backup_left|0} backup code${(st.backup_left|0)===1?'':'s'} left.`
      :'A code from an app on your phone after the password, so a password alone opens nothing.'}
      ${pInfo('Any authenticator app works: Google Authenticator, Microsoft Authenticator, 1Password, Aegis. The code changes every 30 seconds and works once.')}</p>
    <div class="row" style="gap:8px;margin-top:12px;flex-wrap:wrap">
      ${st.on?`<button class="endbtn" onclick="twoStepOff()">Switch it off…</button>`
             :`<button class="pact" onclick="twoStepOpen()">Set it up</button>`}
    </div>
    ${st.on?`<label style="margin-top:14px">Ask my phone chats for the code after they've been quiet for
      ${pInfo('Your own Telegram and WhatsApp chats. After this long with no message, the next one has to be your code before anything runs. Telegram deletes the code from the chat; WhatsApp can’t.')}</label>
      <select id="ts-phone" onchange="twoStepPhone(this.value)" style="max-width:220px">${H.map(([v,l])=>`<option value="${v}" ${v===hrs?'selected':''}>${l}</option>`).join('')}</select>`:''}
  </div>`;
}
function twoStepSheet(build){
  const scr=document.createElement('div');scr.className='dlg-scrim';
  const dlg=document.createElement('div');dlg.className='dlg ts-dlg';dlg.setAttribute('role','dialog');dlg.setAttribute('aria-modal','true');
  scr.appendChild(dlg);document.body.appendChild(scr);
  const close=()=>{scr.remove();twoStepLoad().then(()=>{if(typeof refreshApp==='function'){refreshApp('syssettings');refreshApp('users')}})};
  scr.addEventListener('keydown',e=>{if(e.key==='Escape')close()});
  build(dlg,close);
  return {scr,dlg,close};
}
function twoStepEl(tag,props,...kids){const e=document.createElement(tag);Object.assign(e,props||{});kids.forEach(k=>k!=null&&e.append(k));return e}
async function twoStepOpen(){
  let got;
  try{got=await apiJSON('/api/totp/start',{method:'POST',headers:{'Content-Type':'application/json'},body:'{}'})}
  catch(e){return toast(e.message||'Could not start it',{kind:'err'})}
  twoStepSheet((dlg,close)=>{
    const ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');
    svg.setAttribute('viewBox',`0 0 ${got.qr.size} ${got.qr.size}`);svg.setAttribute('class','ts-qr');svg.setAttribute('aria-label','QR code for your authenticator app');
    const bg=document.createElementNS(ns,'rect');bg.setAttribute('width',got.qr.size);bg.setAttribute('height',got.qr.size);bg.setAttribute('fill','#fff');
    const p=document.createElementNS(ns,'path');p.setAttribute('d',got.qr.d);p.setAttribute('fill','#000');
    svg.append(bg,p);
    const secret=(got.secret||'').replace(/(.{4})/g,'$1 ').trim();got.secret='';
    const code=twoStepEl('input',{className:'dlg-in',type:'text',inputMode:'numeric',autocomplete:'one-time-code',placeholder:'Six-digit code',maxLength:8});
    const msg=twoStepEl('div',{className:'ts-err'});
    const ok=twoStepEl('button',{className:'dlg-ok',textContent:'Switch it on'});
    const cancel=twoStepEl('button',{className:'dlg-cancel',textContent:'Cancel',onclick:close});
    const go=async()=>{
      msg.textContent='';ok.disabled=true;
      try{const r=await apiJSON('/api/totp/confirm',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({code:code.value})});
        twoStepBackup(dlg,close,r.backup||[])}
      catch(e){msg.textContent=e.message||'That code doesn’t match.';ok.disabled=false;code.select()}
    };
    ok.onclick=go;code.addEventListener('keydown',e=>{if(e.key==='Enter')go()});
    dlg.append(twoStepEl('div',{className:'dlg-t',textContent:'Set up two-step sign-in'}),
      twoStepEl('div',{className:'dlg-m',textContent:'1. Open your authenticator app and scan this code.'}),
      svg,
      twoStepEl('div',{className:'ts-secret'},twoStepEl('span',{className:'mut',textContent:'Can’t scan? Type this key: '}),twoStepEl('code',{textContent:secret})),
      twoStepEl('div',{className:'dlg-m',textContent:'2. Type the six digits the app shows for Bento.'}),
      code,msg,twoStepEl('div',{className:'dlg-b'},cancel,ok));
    code.focus();
  });
}
function twoStepBackup(dlg,close,codes){
  const text=codes.join('\n');
  const copy=twoStepEl('button',{className:'dlg-cancel',textContent:'Copy',onclick:()=>{navigator.clipboard.writeText(text).then(()=>toast('Copied',{kind:'ok'}),()=>{})}});
  const save=twoStepEl('button',{className:'dlg-cancel',textContent:'Download',onclick:()=>{
    const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([text+'\n'],{type:'text/plain'}));a.download='bento-backup-codes.txt';
    document.body.append(a);a.click();a.remove()}});
  const tick=twoStepEl('input',{type:'checkbox'});
  const done=twoStepEl('button',{className:'dlg-ok',textContent:'Done',disabled:true,onclick:close});
  tick.onchange=()=>{done.disabled=!tick.checked};
  dlg.replaceChildren(twoStepEl('div',{className:'dlg-t',textContent:'Two-step sign-in is on'}),
    twoStepEl('div',{className:'dlg-m',textContent:'Keep these backup codes somewhere safe. Each one signs you in once if you lose your phone. Bento won’t show them again.'}),
    twoStepEl('div',{className:'ts-codes'},...codes.map(c=>twoStepEl('code',{textContent:c}))),
    twoStepEl('div',{className:'dlg-b'},copy,save),
    twoStepEl('label',{className:'ts-tick'},tick,twoStepEl('span',{textContent:'I’ve kept them somewhere safe.'})),
    twoStepEl('div',{className:'dlg-b'},done));
}
async function twoStepOff(){
  twoStepSheet((dlg,close)=>{
    const pw=twoStepEl('input',{className:'dlg-in',type:'password',autocomplete:'current-password',placeholder:'Your password'});
    const code=twoStepEl('input',{className:'dlg-in',type:'text',inputMode:'numeric',autocomplete:'one-time-code',placeholder:'A code from the app, or a backup code'});
    const msg=twoStepEl('div',{className:'ts-err'});
    const ok=twoStepEl('button',{className:'dlg-ok danger',textContent:'Switch it off'});
    ok.onclick=async()=>{msg.textContent='';ok.disabled=true;
      try{await apiJSON('/api/totp/off',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:pw.value,code:code.value})});
        toast('Two-step sign-in is off.',{kind:'ok'});close()}
      catch(e){msg.textContent=e.message||'That didn’t work.';ok.disabled=false}};
    dlg.append(twoStepEl('div',{className:'dlg-t',textContent:'Switch off two-step sign-in?'}),
      twoStepEl('div',{className:'dlg-m',textContent:'Your password alone will sign you in again. Prove it’s you first.'}),
      pw,code,msg,twoStepEl('div',{className:'dlg-b'},twoStepEl('button',{className:'dlg-cancel',textContent:'Cancel',onclick:close}),ok));
    pw.focus();
  });
}
async function twoStepPhone(v){
  try{await apiJSON('/api/phone-lock',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({hours:+v})});
    toast(+v?'Your phone chats will ask for the code after that long.':'Your phone chats won’t ask for the code.',{kind:'ok'})}
  catch(e){toast(e.message||'Could not save that',{kind:'err'})}
}
/* the reminder: once a page load, only for somebody who can set it up and hasn't, at most weekly */
async function twoStepNudge(){
  const st=await twoStepLoad();
  if(!st||!st.nudge)return;
  toast('Add a second step to your sign-in: a code from an app on your phone, so a password alone opens nothing.',
    {kind:'warn',ms:20000,label:'Set it up',go:()=>twoStepOpen()});
  setTimeout(()=>{fetch('/api/totp/later',{method:'POST'}).catch(()=>{})},1000);
}
setTimeout(twoStepNudge,9000);
