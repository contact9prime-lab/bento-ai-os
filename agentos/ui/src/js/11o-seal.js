/* ================= Your secrets: sealed with your password (seal.py) ======================
   Each account's vault and website sign-ins are locked with a key made from that person's
   password. While they're signed in, half of it sits in this browser's cookie and half on the
   server, so neither alone opens anything. This file is the desktop's part:
   - `seal_need` (09-websocket.js) asks this page to lend its half to one mission step;
   - after a server restart the server holds no half, so the card (and one toast) asks for the
     password once;
   - a recovery code is shown once, by `sealShowCode`, when an account is first sealed here
     (the first account made from the desktop) or a new one is asked for.
   Faces: GUI and SUI, this card and the sign-in page (login.html). TUI: `bento vault`, which
   says the vault is sealed and that it opens from a signed-in browser.
   `var`, not `let`: the bundle's TDZ trap. */
var SEAL={st:null,told:false,items:[]};

async function sealLoad(){
  try{SEAL.st=await apiJSON('/api/seal')}catch(e){SEAL.st=null}
  // what the vault keeps, by name (never a value): on a machine with no accounts too
  try{SEAL.items=(await apiJSON('/api/vault')).items||[]}catch(e){SEAL.items=[]}
  return SEAL.st;
}

/* Revoke one secret (kept, and used by nothing) or put it back in use. */
function sealSwitch(x){
  const b=document.createElement('button');b.className='endbtn seal-sw';b.textContent=x.revoked?'Reinstate':'Revoke';
  b.setAttribute('aria-label',(x.revoked?'Reinstate ':'Revoke ')+x.label);
  b.onclick=async()=>{
    if(!x.revoked&&!await osDialog({title:'Revoke “'+x.label+'”?',
      message:'Nothing can use it until you reinstate it. It stays in your vault, so you won’t have to type it in again.',confirmText:'Revoke'}))return;
    b.disabled=true;
    try{await apiJSON('/api/vault/item',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({name:x.name,on:!!x.revoked})});
      toast(x.revoked?'✓ '+x.label+' is in use again':'✓ '+x.label+' is revoked. Nothing uses it until you reinstate it.')}
    catch(e){toast(e.message||'could not change it',{kind:'err'})}
    renderSeal();
  };
  return b;
}
function sealWhen(t){return t?new Date(t*1000).toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'}):''}

/* One step of a mission needs the key and this page is the person's: lend this browser's half
   (the cookie goes with the request; script never reads it). Said in a quiet toast. */
async function sealLend(ev){
  try{
    const r=await fetch('/api/seal/lend',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({ticket:ev.ticket})});
    const d=await r.json().catch(()=>({}));
    if(d.ok&&ev.why)toast('Opened for a mission: '+ev.why,{kind:'info'});
  }catch(e){}
}

/* The code is shown once and never stored: copy it, download it, and say it was kept. */
function sealShowCode(code,why){
  return new Promise(res=>{
    const mk=(t,c,txt)=>{const e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e};
    const scr=mk('div','dlg-scrim');const dlg=mk('div','dlg seal-dlg');dlg.setAttribute('role','dialog');
    dlg.setAttribute('aria-modal','true');
    const ok=mk('button','dlg-ok','Continue');
    const tick=document.createElement('input');tick.type='checkbox';tick.onchange=()=>{lab.classList.toggle('ask',false)};
    const lab=mk('label','seal-tick');lab.append(tick,mk('span','',"I've saved it somewhere safe. Bento won't show it again."));
    const copy=mk('button','dlg-cancel','Copy');
    copy.onclick=async()=>{copy.textContent=await copyWords(code)?'✓ Copied':'Select it and copy'};
    const save=mk('button','dlg-cancel','Download');
    save.onclick=()=>{const a=document.createElement('a');a.download='bento-recovery-code.txt';
      a.href=URL.createObjectURL(new Blob(['Bento recovery code\n\n'+code+'\n\nKeep this somewhere safe, away from this computer.\n'],{type:'text/plain'}));
      document.body.append(a);a.click();a.remove()};
    const row=mk('div','dlg-b');row.append(copy,save);
    dlg.append(mk('div','dlg-icn','🔑'),mk('div','dlg-t','Save your recovery code'),mk('div','dlg-m',why||''),
      (()=>{const c=mk('div','seal-code');code.split('-').forEach((g,i,a)=>c.append(mk('span','',g+(i<a.length-1?'-':''))));return c})(),row,lab,(()=>{const b=mk('div','dlg-b');b.append(ok);return b})());
    scr.append(dlg);document.body.append(scr);
    ok.onclick=()=>{
      // the button says why, rather than doing nothing: the tick is the one thing it needs
      if(!tick.checked){lab.classList.add('ask');tick.focus();return}
      scr.remove();res(true)};
    tick.focus();
  });
}

/* Settings → Accounts → Your secrets */
async function renderSeal(){
  const box=document.getElementById('seal-card');if(!box)return;
  const st=await sealLoad();
  if(!st){box.replaceChildren();return}
  const mk=(t,c,txt)=>{const e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e};
  const g=mk('div','pgroup chan');g.dataset.f='secrets sealed vault password recovery code encrypted';
  g.append(mk('h3','','Your secrets'));
  const hint=mk('div','ghint',st.detail||'');g.append(hint);
  const row=(title,sub,ctl,cls)=>{const r=mk('div','prow'+(cls?' '+cls:''));const l=mk('div','pl');l.append(mk('b','',title),mk('small','',sub));
    const c=mk('div','pc');if(ctl)c.append(...ctl);r.append(l,c);return r};
  if(st.sealed){
    if(!st.open){
      const pw=document.createElement('input');pw.type='password';pw.placeholder='Your password';pw.autocomplete='current-password';
      const b=mk('button','endbtn','Open');
      b.onclick=async()=>{b.disabled=true;
        try{await apiJSON('/api/seal/open',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:pw.value})});
          toast('✓ Your secrets are open while you’re signed in');renderSeal()}
        catch(e){toast(e.message||'that did not open it',{kind:'err'})}finally{b.disabled=false}};
      pw.onkeydown=e=>{if(e.key==='Enter')b.click()};
      g.append(row('Closed since Bento restarted','Secrets set to only while you’re signed in wait for your password once.',[pw,b]));
    }else{
      g.append(row('Open while you’re signed in','Missions can use them while a page of yours is open, even locked.'));
    }
    const when=st.code_at?new Date(st.code_at*1000).toLocaleDateString(undefined,{day:'numeric',month:'short',year:'numeric'}):'';
    const nb=mk('button','endbtn','New code');
    nb.onclick=async()=>{
      const pw=await sealAskPassword('A new recovery code','The old one stops working. Enter your password to make a new one.');
      if(!pw)return;
      try{const d=await apiJSON('/api/seal/code',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:pw})});
        await sealShowCode(d.recovery_code,'This replaces your old recovery code. If you forget your password, it is the only way back to your saved passwords and website sign-ins.');
        renderSeal()}catch(e){toast(e.message||'could not make a new code',{kind:'err'})}};
    g.append(row('Recovery code',when?'Made '+when+'. Shown once, never kept on this machine.':'Shown once, never kept on this machine.',[nb]));
  }
  // What the vault keeps: names and what each is for, never a value. A sealed account also
  // picks how long each works with nobody signed in. Revoked is kept and used by nothing.
  const away={};(st.secrets||[]).forEach(x=>{away[x.name]=x});
  const items=SEAL.items||[];
  if(items.length){
    const h=mk('div','seal-awayh');h.append(mk('b','','What your vault keeps'));
    h.append(pInfoEl('Names only. Nothing here, and nothing in Bento, can show you or an agent what one holds.'
      +(st.sealed&&st.away_cost?' '+st.away_cost:'')));
    g.append(h,mk('div','ghint',st.sealed
      ?'Pick how long each one works with nobody signed in. Revoke one and nothing uses it until you reinstate it.'
      :'Revoke one and nothing uses it until you reinstate it.'));
    items.forEach(x=>{
      const a=away[x.name];
      const sub=x.revoked?'Revoked '+sealWhen(x.revoked_at)+'. Kept, and used by nothing.'
        :(a?a.words:(x.at?'Put away '+sealWhen(x.at)+'.':''));
      g.append(row(x.label,sub,(a&&!x.revoked?[sealAwaySelect(a)]:[]).concat([sealSwitch(x)]),'seal-item'+(x.revoked?' off':'')));
    });
  }else if(!st.sealed){
    g.append(mk('div','ghint','Nothing is kept yet. A password or a key you give Bento is put here, and config keeps only its name.'));
  }
  box.replaceChildren(g);
}

/* The ⓘ beside a heading: one or two sentences, shown on hover, focus or tap. */
function pInfoEl(text){
  const b=document.createElement('button');b.type='button';b.className='pinfo';b.textContent='i';
  b.dataset.tip=text;b.setAttribute('aria-label',text);
  return b;
}

/* How long one secret works while you're away (away.py). Switching one on needs your key,
   which this browser carries; after a restart, the password is asked once first. */
var SEAL_CHOICES=[['off','Only while I’m signed in'],['always','Until I revoke it'],
  ['d7','For 7 days'],['d30','For 30 days'],['once','Once, for the next run']];
function sealAwaySelect(x){
  const sel=document.createElement('select');sel.className='seal-away';sel.setAttribute('aria-label','While you’re away: '+x.label);
  const cur=x.mode==='until'?'until':x.mode;
  SEAL_CHOICES.forEach(([v,t])=>{const o=document.createElement('option');o.value=v;o.textContent=t;sel.append(o)});
  if(cur==='until'&&x.until){const o=document.createElement('option');o.value='until';
    o.textContent='Until '+new Date(x.until*1000).toLocaleDateString(undefined,{day:'numeric',month:'short'});sel.append(o)}
  sel.value=cur;
  sel.onchange=async()=>{
    const v=sel.value;if(v==='until')return;
    const body={name:x.name,mode:v.startsWith('d')?'until':v};if(v.startsWith('d'))body.days=+v.slice(1);
    const send=()=>fetch('/api/seal/away',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    sel.disabled=true;
    try{
      let r=await send();
      if(r.status===409){
        const pw=await sealAskPassword('Your password','Bento needs your key once to make the copy that works while you’re away.');
        if(!pw){renderSeal();return}
        const o=await fetch('/api/seal/open',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({password:pw})});
        if(!o.ok){const d=await o.json().catch(()=>({}));toast(d.error||'that did not open it',{kind:'err'});renderSeal();return}
        r=await send();
      }
      const d=await r.json().catch(()=>({}));
      if(!r.ok)toast(d.error||'could not change it',{kind:'err'});
      else toast('✓ '+x.label+': '+((d.secrets||[]).find(y=>y.name===x.name)||{}).words);
    }catch(e){toast('could not change it',{kind:'err'})}
    renderSeal();
  };
  return sel;
}

function sealAskPassword(title,msg){
  return new Promise(res=>{
    const mk=(t,c,txt)=>{const e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e};
    const scr=mk('div','dlg-scrim');const dlg=mk('div','dlg');
    const pw=document.createElement('input');pw.type='password';pw.placeholder='Your password';pw.className='seal-pw';
    const ok=mk('button','dlg-ok','Continue'),no=mk('button','dlg-cancel','Cancel');
    const b=mk('div','dlg-b');b.append(no,ok);
    dlg.append(mk('div','dlg-t',title),mk('div','dlg-m',msg),pw,b);scr.append(dlg);document.body.append(scr);
    const done=v=>{scr.remove();res(v)};
    ok.onclick=()=>done(pw.value);no.onclick=()=>done('');
    pw.onkeydown=e=>{if(e.key==='Enter')done(pw.value);if(e.key==='Escape')done('')};
    pw.focus();
  });
}

/* Once per page: a sealed account whose server forgot its half (a restart) is told where to
   open it, with the door. Quiet otherwise. */
async function sealBoot(){
  const st=await sealLoad();
  if(!st||!st.sealed||st.open||SEAL.told)return;
  // only what is set to "only while I'm signed in" is closed: the rest works while you're away
  const closed=(st.secrets||[]).filter(x=>!x.away);
  if(st.secrets&&!closed.length)return;
  SEAL.told=true;
  toast((closed.length?`Bento restarted, so ${closed.length===1?closed[0].label+' is':closed.length+' of your secrets are'} closed until you sign in. `
    :'Bento restarted, so your secrets are closed. ')+'Enter your password once to open '+(closed.length===1?'it.':'them.'),
    {label:'Open',go:()=>{if(typeof placeSettings==='function')placeSettings('accounts','Your secrets')()}});
}
