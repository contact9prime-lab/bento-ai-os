/* ---------------- Bento's own browser (agentos/ownbrowser.py) ----------------
   A Chromium that this machine fetches for Bento on an admin's yes and keeps in Bento's own
   folder, so the Web window, recordings and pictures of pages work on a machine that has no
   browser. One card, drawn wherever it is needed: the Web window when it can't open, and
   Settings → System. Built with text nodes: a library's name or an error is not ours.

   Faces: GUI and SUI are this card. TUI: `bento browser`, and the installer asks once. */
var OWNB={st:null};
async function ownbLoad(){
  try{OWNB.st=await apiJSON('/api/browser/own')}catch(e){OWNB.st={line:e.message||'could not read it',can_install:false}}
  return OWNB.st;
}
function ownbPaintAll(){document.querySelectorAll('.ownb-box').forEach(ownbPaint)}
function ownbMB(n){return Math.round((n||0)/1048576)}
function ownbPaint(el){
  const s=OWNB.st||{},own=s.own||null;
  const mk=(t,c,txt)=>{const e=document.createElement(t);if(c)e.className=c;if(txt!=null)e.textContent=txt;return e};
  // in the Web window the sentence above the card already says there is none: once is enough
  const said=el.classList.contains('ownb-web')&&!own&&!s.busy&&s.can_install;
  const kids=said?[]:[mk('p','ownb-line',s.busy?(own?'Getting the newer browser. The one Bento has keeps working until it is here.':'Getting Bento’s browser.'):(s.line||''))];
  if(s.busy){
    const pct=s.total?Math.min(100,Math.round(100*s.got/s.total)):0;
    const bar=mk('div','ownb-bar');const fill=mk('i');fill.style.width=pct+'%';bar.append(fill);
    bar.setAttribute('role','progressbar');bar.setAttribute('aria-valuenow',pct);
    kids.push(bar,mk('p','ownb-small',s.total?`Downloading: ${ownbMB(s.got)} of ${ownbMB(s.total)} MB`:'Starting the download…'));
  }else{
    const row=mk('div','ownb-btns');
    if(own&&(own.missing||[]).length){
      const b=mk('button','pact','Check again');b.onclick=async()=>{b.disabled=true;
        try{OWNB.st=await apiJSON('/api/browser/own/recheck',{method:'POST'})}catch(e){toast(e.message,{kind:'err'})}
        ownbPaintAll();if(typeof BROWSER_STATE!=='undefined'){BROWSER_STATE.status=null;refreshApp('browser')}};
      row.append(b);
    }else if(s.can_install){
      const b=mk('button',own&&!s.stale?'endbtn':'pact',own?'Update it':`Download Bento’s browser (${s.size||'about 170 MB'})`);
      b.onclick=()=>ownbGo(!!own);row.append(b);
    }
    if(own){const r=mk('button','endbtn','Remove');r.onclick=ownbRemove;row.append(r)}
    // Ubuntu's AppArmor blocks Chromium's sandbox for Bento's browser until it has a rule
    if(s.sandbox&&s.sandbox.needed){
      kids.push(mk('p','ownb-small ownb-err',s.sandbox.line||''));
      const a=mk('button','pact',"Let Bento’s browser run");a.onclick=()=>ownbSandbox(a);row.prepend(a);
    }
    if(row.children.length)kids.push(row);
    if(s.can_install&&!own)kids.push(mk('p','ownb-small',`${s.source||''}. ${s.licence||''}. It goes into Bento’s own folder and needs no admin password.`));
    if(s.can_install&&!el.classList.contains('ownb-web')){
      // the machine's switch: may a start fetch it by itself (ownbrowser.auto_due)
      const lab=mk('label','ownb-small ownb-auto');const cb=document.createElement('input');cb.type='checkbox';cb.checked=s.auto!==false;
      cb.onchange=async()=>{try{OWNB.st=await apiJSON('/api/browser/own/auto',{method:'PUT',headers:{'Content-Type':'application/json'},body:JSON.stringify({on:cb.checked})})}
        catch(e){toast(e.message,{kind:'err'});cb.checked=!cb.checked}};
      lab.append(cb,document.createTextNode(' Get it by itself when Bento has none'));kids.push(lab);
    }
    if(s.last&&!s.last.ok&&s.last.words){const w=String(s.last.words);
      kids.push(mk('p','ownb-small ownb-err','Last try: '+w+(/[.!?]$/.test(w)?'':'.')))}
  }
  el.replaceChildren(...kids);
}
async function ownbGo(force){
  try{await apiJSON('/api/browser/own/install',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({force:!!force})})}
  catch(e){return toast(e.message||'It could not start',{kind:'err'})}
  if(OWNB.st)Object.assign(OWNB.st,{busy:true,got:0,total:0});
  ownbPaintAll();
}
async function ownbRemove(){
  if(!await osDialog({title:'Remove Bento’s browser?',message:'Bento goes back to the browser installed on this machine, if there is one. Your sign-ins are kept.',confirmText:'Remove',danger:true}))return;
  try{OWNB.st=await apiJSON('/api/browser/own',{method:'DELETE'})}catch(e){return toast(e.message,{kind:'err'})}
  ownbPaintAll();if(typeof BROWSER_STATE!=='undefined')BROWSER_STATE.status=null;
}
function ownbEvent(ev){
  if(ev.phase==='progress'){if(OWNB.st){Object.assign(OWNB.st,{busy:true,got:ev.got,total:ev.total});ownbPaintAll()}return}
  // one nobody asked for that didn't come is in Logs and in the Web window, not over your work
  if(ev.asked!==false||ev.ok)toast(ev.words||'Done',{kind:ev.ok?'ok':'warn'});
  if(typeof BROWSER_STATE!=='undefined')BROWSER_STATE.status=null;
  ownbLoad().then(()=>{ownbPaintAll();if(ev.ok)refreshApp('browser')});
}
/* One AppArmor rule for Bento's browser, written as root (it asks for the password where it can,
   else says the commands). The same door the Web window's error offers. */
async function ownbSandbox(btn){
  if(btn)btn.disabled=true;
  try{const r=await fetch('/api/browser/own/sandbox',{method:'POST'});const d=await r.json().catch(()=>({}));
    if(r.ok){toast(d.words||'Done',{kind:'ok'});OWNB.st=null;await ownbLoad();ownbPaintAll();
      if(typeof BROWSER_STATE!=='undefined'){BROWSER_STATE.status=null;refreshApp('browser')}}
    else await osDialog({title:'It needs your password',message:d.error||'It could not be added from here.',confirmText:'OK'})}
  catch(e){toast(e.message,{kind:'err'})}
  if(btn)btn.disabled=false;
}
