/* ================= Settings → System → Put Bento in the cloud =================
   Asked for as "deploy it quickly to the cloud, really quick and noob for anyone, so sso and
   done", then "make it something that works well and seamless … for free". Two things live here:

   Railway (agentos/railway.py), first: sign in on Railway's own page and Bento makes the
   machine there, with its disk and its address, and pairs it with this one. No form, no
   bucket. The card walks five states read from ONE answer (/api/cloud/railway): not signed
   in, ready, working, up, stopped. Every state is found again after an await, because a
   `cloud` event repaints the card while a request is in flight.

   The other ways (agentos/clouddeploy.py), folded under it: Render's button with a storage
   bucket, Fly.io, your own server. Those deploy nothing: they open the host's page.

   Faces: GUI and SUI are this card (a link opens in the host's browser at the machine and in
   this browser from a phone, the fileOpen rule). The TUI is `bento cloud railway` and
   `bento cloud`, the same functions and the same list. */
var CLOUDDEP=CLOUDDEP||{d:null};

async function paintCloudDeploy(){
  const el=document.getElementById('cd-box');if(!el)return;
  let d;try{d=await apiJSON('/api/cloud/deploy')}catch(e){el.innerHTML=`<span class="mut">${esc(e.message)}</span>`;return}
  CLOUDDEP.d=d;
  let rw=null;try{rw=await apiJSON('/api/cloud/railway')}catch(e){rw=null}
  CLOUDDEP.rw=rw;
  const opts=d.options||[];
  const top=opts.find(o=>o.recommended)||opts[0];
  const rest=opts.filter(o=>o!==top&&o.id!=='railway');   // Railway has its own box, above
  CLOUDDEP.url=top.url;
  const steps=o=>`<ol class="cd-steps">${(o.steps||[]).map(s=>`<li>${o.kind==='commands'
      ?`<code>${esc(s)}</code>`:esc(s)}</li>`).join('')}</ol>`;
  /* This machine, when it is a cloud machine whose host forgets its disk (keep.py):
     where its memory is kept, or the plain fact that it forgets. */
  const h=d.here||{};
  const here=h.line?`<div class="bk-box cd-here cd-${esc(h.kind||'')}">
      <span><b>This machine</b></span>
      <span>${esc(h.line)}</span>
      ${h.saved_at?`<span class="mut">Saved ${sbAgo(h.saved_at)}${h.saved_bytes?`, ${bkSize(h.saved_bytes)}`:''}${h.restored_at?` · brought back ${sbAgo(h.restored_at)}`:''}</span>`:''}
      ${h.restore_note&&!h.saved_at?`<span class="mut">${esc(h.restore_note)}</span>`:''}
      ${h.enabled?`<div><button class="endbtn" onclick="cloudKeepSave(this)">Save now</button></div>`:''}
    </div>`:'';
  const render=`<div class="bk-box">
      <span><b>${esc(top.title)}</b> <span class="mut">· ${top.free?'free':'easiest'}</span></span>
      <span class="mut">${esc(top.how)}</span>
      ${top.storage?cloudStorageStep(top.storage):''}
      <div class="cd-pass"><span class="mut">${top.storage?'2. ':''}A password you could use</span>
        <span class="cd-pass-row"><input id="cd-pw" readonly value="${esc(d.passphrase)}" spellcheck="false">
          <button class="endbtn" onclick="cloudDeployCopy()">Copy</button>
          <button class="endbtn" title="Another one" onclick="paintCloudDeploy()">↻</button></span></div>
      <div class="cd-step">${top.storage?'<span class="mut">3. Fill in the password and the bucket on Render\u2019s page.</span>':''}
        <div><button class="save cd-go" onclick="cloudDeployOpen(CLOUDDEP.url)">Deploy on ${esc(top.title)}</button></div></div>
      <span class="mut">${esc(top.costs)} ${pInfo((top.steps||[]).join(' '))}</span>
    </div>`;
  /* The two moves once a machine is up. Railway pairs by itself, so with Railway on top these
     belong to the other ways and sit under them. */
  const after=`<div class="cd-after"><span class="mut">Once it's up</span>
      <div><button class="endbtn" onclick="cloudDeployGo('sb-box')">Pair it as your standby</button>
        <button class="endbtn" onclick="cloudDeployGo('bk-make')">Move this machine there</button></div></div>`;
  /* Railway first when this server has it; an older server answers nothing and Render stays on top. */
  el.innerHTML=`${here}${rw?`<div class="bk-box cd-rw" id="cd-rw">${cloudRailwayHTML(rw)}</div>`:render}
    <details class="cd-more"><summary>Other ways</summary>
      ${rw?`<div class="cd-way">${render}</div>`:''}
      ${rest.map(o=>`<div class="cd-way"><b>${esc(o.title)}</b> <span class="mut">${esc(o.how)}</span>
        ${steps(o)}<span class="mut">${esc(o.costs)}${o.https?'':' No HTTPS of its own.'}</span></div>`).join('')}
      <div class="cd-way"><b>Not offered</b>${Object.entries(d.not_offered||{}).map(([k,v])=>
        `<span class="mut">${esc(k)}: ${esc(v)}</span>`).join('')}</div>
      ${rw?after:''}
    </details>
    ${rw?'':after}`;
}

/* Step 1: where its memory is kept. The recommended service is a button; the others, and
   the steps for each, are folded under it so the card stays three lines tall. */
function cloudStorageStep(list){
  const top=list.find(p=>p.recommended)||list[0];
  CLOUDDEP.signup=top.signup;
  const how=p=>`<div class="cd-way"><b>${esc(p.name)}</b>${p.free?` <span class="mut">${esc(p.free)}. ${esc(p.card)}</span>`:''}
      <ol class="cd-steps">${p.steps.map(x=>`<li>${esc(x)}</li>`).join('')}<li>Endpoint: ${esc(p.endpoint)}</li></ol>
      ${p.signup?`<div><button class="endbtn" onclick="cloudDeployOpen(${esc(JSON.stringify(p.signup))})">Open ${esc(p.name)}</button></div>`:''}</div>`;
  return `<div class="cd-step"><span class="mut">1. A free storage bucket for its memory. ${esc(top.name)}: ${esc(top.free)}. ${esc(top.card)}</span>
      <div><button class="endbtn" onclick="cloudDeployOpen(CLOUDDEP.signup)">Make a ${esc(top.name.split(' ')[0])} bucket</button>
        ${pInfo('Your password seals everything before it leaves the machine, so the storage only ever holds noise.')}</div>
      <details class="cd-more cd-how"><summary>How, and other storage</summary>${list.map(how).join('')}</details></div>`;
}

/* At the machine the host's own browser opens it; from a phone, this browser does,
   because the host's would open in another room. */
function cloudDeployOpen(url){
  if(typeof remoteClient==='function'&&remoteClient()){window.open(url,'_blank','noopener');return}
  openHost({url});
}

/* navigator.clipboard exists only on HTTPS or localhost; a phone on the LAN over plain
   HTTP has none, so fall back to selecting the text and the old copy command. */
function cloudDeployCopy(id){
  const i=document.getElementById(id||'cd-pw');if(!i)return;
  const done=()=>toast('password copied');
  if(navigator.clipboard&&window.isSecureContext){navigator.clipboard.writeText(i.value).then(done,()=>{});return}
  i.focus();i.select();try{document.execCommand('copy');done()}catch(e){toast('select it and copy it yourself')}
}

async function cloudKeepSave(b){
  b.disabled=true;b.textContent='Saving…';
  try{const r=await fetch('/api/keep/save',{method:'POST'});const d=await r.json();
    if(!r.ok)throw new Error(d.error||'could not save');
    toast(d.saved?`Saved to ${d.where} (${bkSize(d.bytes)})`:'Nothing changed since the last save.');
  }catch(e){toast(e.message)}
  paintCloudDeploy();
}

function cloudDeployGo(id){
  const el=document.getElementById(id);
  if(el&&typeof setSubReveal==='function')setSubReveal(el);
  if(el)el.scrollIntoView({behavior:'smooth',block:'center'});
}

/* ---- Railway: sign in, and Bento makes the machine (agentos/railway.py) ---- */

function cloudRailwayHTML(rw){
  const dep=rw.deploy||{}, who=rw.who||{}, p=rw.plan||{};
  const head=tag=>`<span><b>Railway</b> <span class="mut">· ${esc(tag)}</span></span>`;
  const note=`<span class="mut">${esc(rw.costs)} ${pInfo(rw.limits)}</span>`
    +(rw.standin?`<span class="mut">Talking to a stand-in, not to Railway.</span>`:'');
  const signedAs=`<span class="mut">Signed in as ${esc(who.email||who.name||'your Railway account')} ·
      <a href="#" onclick="cloudRailwaySignOut();return false">Sign out</a></span>`;
  // Signed out while something it made is still on Railway: Remove and Try again need a
  // sign-in, so the card offers one instead of buttons that would only be refused.
  const again=rw.signed_in?'':`<span class="mut">Sign in again to ${dep.stage==='up'?'remove it':'try again or remove what it made'} from here.</span>
      ${cloudRailwayTail()}<div class="cd-rw-row"><button class="${tailHttpPage()?'endbtn':'save'} cd-go" onclick="cloudRailwayStart(this)">Continue with Railway</button></div>
      ${cloudRailwayBack(rw)}`;
  const board=dep.project_id&&rw.dashboard?`<button class="endbtn" onclick="cloudDeployOpen(${esc(JSON.stringify(rw.dashboard))})">Open on Railway</button>`:'';
  // working: the steps arrive as events and move this line in place (cloudRailwayStep)
  if(rw.busy)return `${head('setting it up')}
    <span class="cd-rw-live"><span class="cd-spin" aria-hidden="true"></span><span id="cd-rw-words">${esc(dep.words||'Working')}</span></span>
    <span class="mut">The first build takes about five minutes. You can leave this page.</span>${board?`<div>${board}</div>`:''}`;
  if(dep.stage==='up'){
    const now=(rw.now||{}).words;
    return `${head('up')}
      <span>Your Bento is at <a href="#" onclick="cloudDeployOpen(${esc(JSON.stringify(dep.url))});return false">${esc(dep.url)}</a></span>
      <span class="mut">${dep.paired?'Paired as this machine\u2019s standby. It takes over while this computer is away.'
        :esc(dep.pair_note||'Sign in there with the password you chose.')}${now?` Railway says it is ${esc(now)}.`:''}</span>
      <div class="cd-rw-row"><button class="save cd-go" onclick="cloudDeployOpen(${esc(JSON.stringify(dep.url))})">Open it</button>
        ${board}${rw.signed_in?`<button class="endbtn" onclick="cloudRailwayRemove()">Remove…</button>`:''}</div>
      ${rw.signed_in?signedAs:again}${note}`;
  }
  if(dep.stage==='failed'){
    const retry=rw.signed_in&&rw.retry?`<button class="save cd-go" onclick="cloudRailwayRetry(this)">Try again</button>`:'';
    const remove=rw.signed_in&&dep.project_id?`<button class="endbtn" onclick="cloudRailwayRemove()">Remove what it made…</button>`:'';
    const fresh=!dep.project_id?`<button class="save cd-go" onclick="cloudRailwayForget()">Try again</button>`:'';
    return `${head('stopped')}
      <span class="cd-rw-err">${esc(dep.error||dep.words||'The deploy stopped.')}</span>
      <div class="cd-rw-row">${retry}${remove}${fresh}${board}</div>
      ${rw.signed_in?signedAs:(dep.project_id?again:'')}${note}`;
  }
  if(!rw.signed_in)return `${head('free, sign in and it\u2019s there')}
      <span class="mut">Sign in on Railway\u2019s page and Bento sets up a machine there. No form, no storage bucket, no card.</span>
      ${who.problem?`<span class="cd-rw-err">${esc(who.problem)}</span>`:''}
      ${cloudRailwayTail()}<div class="cd-rw-row"><button class="${tailHttpPage()?'endbtn':'save'} cd-go" onclick="cloudRailwayStart(this)">Continue with Railway</button></div>
      ${cloudRailwayBack(rw)}
      ${note}`;
  // signed in, nothing made: what Deploy will do, the password, and the one choice
  const bad=(p.problems||[])[0];
  return `${head('free, ready to set up')}
      ${signedAs}
      <ol class="cd-steps">${(p.steps||[]).filter(x=>!/standby/.test(x)).map(x=>`<li>${esc(x)}</li>`).join('')}</ol>
      <div class="cd-pass"><span class="mut">Its password. Write it down: Bento doesn\u2019t keep it.</span>
        <span class="cd-pass-row"><input id="cd-rw-pw" value="${esc(rw.passphrase||'')}" spellcheck="false" autocomplete="off">
          <button class="endbtn" onclick="cloudDeployCopy('cd-rw-pw')">Copy</button></span></div>
      ${rw.can_pair===false?`<span class="mut">This machine already has a standby, so the new one starts on its own.</span>`
        :`<label class="cd-rw-tick"><input type="checkbox" id="cd-rw-sb" checked>
        <span>Pair it as this machine\u2019s standby ${pInfo('It holds a sealed copy of this machine and takes over only while this one is away. Untick it to use the cloud Bento on its own.')}</span></label>`}
      ${bad?`<span class="cd-rw-err">${esc(bad)}</span>`:''}
      <div class="cd-rw-row"><button class="save cd-go" onclick="cloudRailwayDeploy(this)">Set it up on Railway</button></div>
      ${note}`;
}

/* Where Railway sends the browser after the sign-in, said before it happens. Railway takes a
   plain-http address only on loopback, so: an https page comes back to itself; the machine's
   own browser comes back on 127.0.0.1; any other http page lands on 127.0.0.1, which doesn't
   load on that device, and the address is pasted here. The box is open from the start then. */
/* A page reached over Tailscale on plain http (http://100.x.y.z:8321, or a .ts.net name without
   https). A sign-in can only come back to https or to loopback, so from here it ends on 127.0.0.1
   on this device. The fix is the machine's https name on the tailnet (tunnel.tailnet_https). */
function tailHttpPage(){
  if(location.protocol!=='http:')return false;
  const h=location.hostname.toLowerCase().replace(/^\[|\]$/g,'');
  const m=h.match(/^100\.(\d+)\./);
  return (m&&+m[1]>=64&&+m[1]<=127)||h.startsWith('fd7a:115c:a1e0:')||h.endsWith('.ts.net');
}
/* Go to this machine's https address on the tailnet, at `back`; turned on first when it isn't
   (tailscale serve, the same switch as Remote access → Publish). Says why when it can't be. */
async function tailHttpsGo(back,b){
  if(b)b.disabled=true;
  try{
    let t=await apiJSON('/api/tunnel/https');
    if(!t.url&&t.can){
      if(!await osConfirm('Give Bento an https address on your tailnet?',
         'It\u2019s '+(t.host||'its Tailscale name')+'. Only your own devices on the tailnet reach it, and they still sign in.')){if(b)b.disabled=false;return}
      const r=await fetch('/api/tunnel',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({action:'start',provider:'tailscale'})});
      const d=await r.json().catch(()=>({}));
      if(!r.ok||!d.url)throw new Error(d.message||d.error||'Tailscale couldn\u2019t publish it');
      t={url:String(d.url).replace(/\/$/,'')};
    }
    if(!t.url)throw new Error(t.why||'This machine has no https address on the tailnet');
    location.href=t.url+back;
  }catch(e){toast(e.message||String(e),{kind:'err'});if(b)b.disabled=false}
}
function tailHttpsHTML(back,what){
  return `<div class="cd-how cd-tail"><span>You\u2019re reaching Bento over Tailscale on plain http, so ${esc(what)} can\u2019t bring you back here. Open Bento at its https address on your tailnet and sign in there. ${pInfo('Over plain http a sign-in can only come back to 127.0.0.1, which is this device, not your Bento. Tailscale gives the machine an https name (machine.tailnet.ts.net) that only your devices reach.')}</span>
      <span class="cd-pass-row"><button class="save" onclick="tailHttpsGo('${jsq(back)}',this)">Use the https address</button></span></div>`;
}

/* Said before Continue, so the better road is read first. */
function cloudRailwayTail(){return tailHttpPage()?tailHttpsHTML('/?railway=open','Railway'):''}

function cloudRailwayBack(rw){
  if(location.protocol==='https:')return rw.waiting
    ?`<span class="mut">Waiting for you on Railway\u2019s page. Tick your workspace when it asks, and Railway brings you back here.</span>`:'';
  if(rw.here)return rw.waiting?`<span class="mut">Waiting for you on Railway\u2019s page. Tick your workspace when it asks.</span>`:'';
  return `<div class="cd-how cd-rw-paste">
      <span class="mut">${tailHttpPage()?'Or: a':'A'}fter you sign in, Railway sends this browser to an address starting http://127.0.0.1, which won\u2019t open on this device. Copy that whole address from the address bar and paste it here. ${pInfo('Railway only returns to an https address or to the machine itself. Open Bento over https (for example its Tailscale name) and it comes straight back here.')}</span>
      <span class="cd-pass-row"><input id="cd-rw-paste" placeholder="http://127.0.0.1:…" spellcheck="false" autocomplete="off">
        <button class="endbtn" onclick="cloudRailwayPaste(this)">Finish</button></span></div>`;
}

/* One place repaints the Railway box, found again each time: the card is rebuilt by any
   Settings redraw, and an event can land while a request is in flight. */
async function cloudRailwayPaint(){
  const box=document.getElementById('cd-rw');if(!box){paintCloudDeploy();return}
  const pw=(document.getElementById('cd-rw-pw')||{}).value;
  let rw;try{rw=await apiJSON('/api/cloud/railway')}catch(e){return}
  if(pw&&!rw.busy)rw.passphrase=pw;          // a password already on screen is the one they copied
  CLOUDDEP.rw=rw;
  const again=document.getElementById('cd-rw');if(again)again.innerHTML=cloudRailwayHTML(rw);
}

async function cloudRailwayPost(path,body){
  const r=await fetch('/api/cloud/railway/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})});
  let d={};try{d=await r.json()}catch(e){}
  if(!r.ok)throw new Error(d.error||'Railway could not be reached');
  return d;
}

async function cloudRailwayStart(b){
  b.disabled=true;
  try{const d=await cloudRailwayPost('start');cloudDeployOpen(d.url)}catch(e){toast(e.message)}
  cloudRailwayPaint();
}

async function cloudRailwayPaste(b){
  const i=document.getElementById('cd-rw-paste');if(!i||!i.value.trim())return;
  b.disabled=true;
  try{await cloudRailwayPost('finish',{pasted:i.value.trim()});toast('Signed in to Railway')}catch(e){toast(e.message)}
  cloudRailwayPaint();
}

async function cloudRailwayDeploy(b){
  const pw=(document.getElementById('cd-rw-pw')||{}).value||'';
  const sb=!!(document.getElementById('cd-rw-sb')||{}).checked;
  b.disabled=true;
  try{await cloudRailwayPost('deploy',{passphrase:pw,standby:sb});toast('Setting up your Bento on Railway')}
  catch(e){toast(e.message)}
  cloudRailwayPaint();
}

async function cloudRailwayRetry(b){
  b.disabled=true;
  try{await cloudRailwayPost('retry');toast('Trying again on what was made')}catch(e){toast(e.message)}
  cloudRailwayPaint();
}

async function cloudRailwayRemove(){
  const dep=(CLOUDDEP.rw||{}).deploy||{};
  const typed=await osPrompt('Remove the Bento on Railway?',{message:`This deletes ${dep.url||'the machine'}, its disk and everything on it. Type remove to go on.`,placeholder:'remove',confirmText:'Remove'});
  if(typed===null)return;
  try{const d=await cloudRailwayPost('remove',{confirm:typed});
    toast(d.standby?'Removed. It was this machine\u2019s standby: unpair it under Cloud standby.':'Removed from Railway');
  }catch(e){toast(e.message)}
  cloudRailwayPaint();
  if(typeof paintStandby==='function')paintStandby();
}

/* A deploy that stopped before it made anything leaves only its sentence: clear it by asking again. */
function cloudRailwayForget(){const rw=CLOUDDEP.rw;if(!rw)return;rw.deploy={};const box=document.getElementById('cd-rw');if(box)box.innerHTML=cloudRailwayHTML(rw)}

/* Signing out leaves a running Bento on Railway where it is, and Bento can't remove it until
   somebody signs in again: so with one there, the person chooses. */
async function cloudRailwaySignOut(){
  const rw=CLOUDDEP.rw||{}, dep=rw.deploy||{};
  if(dep.project_id&&(dep.stage==='up'||dep.stage==='failed')){
    const what=dep.stage==='up'?`Your Bento at ${dep.url||'Railway'} keeps running`:'What the last deploy made stays in your Railway account';
    const pick=await osDialog({title:'Sign out of Railway?',
      message:`${what} after you sign out, and Bento can\u2019t remove it until you sign in again.`,
      confirmText:'Sign out only',altText:'Delete it and sign out',altDanger:true});
    if(pick===false)return;
    if(pick==='alt'){
      const typed=await osPrompt('Delete it from Railway?',{message:`This deletes ${dep.url||'the Bento on Railway'}, its disk and everything on it. Type remove to go on.`,placeholder:'remove',confirmText:'Delete and sign out'});
      if(typed===null)return;
      try{await cloudRailwayPost('remove',{confirm:typed});toast('Removed from Railway')}
      catch(e){toast(e.message,{kind:'err'});cloudRailwayPaint();return}   // still signed in, so it can be tried again
    }
  }
  try{await cloudRailwayPost('signout');toast('Signed out of Railway')}catch(e){toast(e.message)}
  cloudRailwayPaint();
}

/* The server's `cloud` events (09-websocket.js): a step moves the line in place, anything
   else is a new state and repaints the box. */
function cloudRailwayEvent(ev){
  if(ev.what==='step'&&ev.stage!=='up'&&ev.stage!=='failed'){
    const w=document.getElementById('cd-rw-words');
    if(w){w.textContent=ev.words||'Working';return}
  }
  if(ev.what==='signin')toast('Signed in to Railway. Next, set it up.',{label:'Open',go:cloudRailwayCard});
  if(ev.stage==='up')toast('✓ '+(ev.words||'Your Bento is up on Railway'));
  if(ev.stage==='failed')toast(ev.words||'The Railway deploy stopped',{kind:'err'});
  cloudRailwayPaint();
  if(ev.stage==='up'&&typeof paintStandby==='function')paintStandby();
}

/* Settings at this card: the toast's door, and the page Railway's sign-in comes back to. */
function cloudRailwayCard(){
  placeSettings('system','Backup & cloud')();
  setTimeout(()=>{const b=document.getElementById('cd-rw');if(b){if(typeof setSubReveal==='function')setSubReveal(b);b.scrollIntoView({block:'center'})}},700);
}

/* The sign-in's own page links back to /?railway=signedin: say it and open the card, once. */
addEventListener('load',()=>{
  let got='';try{got=new URLSearchParams(location.search).get('railway')||''}catch(e){}
  if(!got)return;
  try{history.replaceState(history.state,'',location.pathname+location.hash)}catch(e){}
  setTimeout(()=>{
    if(got==='signedin')toast('Signed in to Railway. Next, set it up.',{label:'Open',go:cloudRailwayCard});
    cloudRailwayCard();
  },1200);
});
