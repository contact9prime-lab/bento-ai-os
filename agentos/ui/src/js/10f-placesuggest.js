/* ---------------- what you type, then the places it names: Chat's autocomplete ----------------
   Asked for as "in Bento's chat and search all the keywords should be indexed: sometimes I
   would want to say remote, or jail", and then "the first text has to be what the user is
   typing, but it should show autocomplete based on the index".

   While a line is typed in Chat's composer or an app's agent panel and it names a place (a
   word of it, whole or its start; "open", "show me", "go to" are read past), a list opens above
   the field. The first row is your text: Enter sends it, as it always did. Under it are up to
   five places, with where each lives. ↓/↑ move, Enter or Tab opens the one picked, a tap opens
   it, Esc closes the list. Opening a place sends nothing; a short line that only named the
   place is cleared, a longer one stays. The list is placesAll(), so what this account may not
   use is not offered. The prompt bar has its own list and is left out.

   The agent opens places too: the open_place tool asks this page (shellCmd → placeOpen), which
   finds the place with the same index and says what it opened, or why not.

   Faces: GUI and SUI. TUI: `bento help --all` is the terminal's index of the same places. */
var PGO={box:null,el:null,items:[],sel:0,t:0};
var PGO_FIELDS='#input,.cp-in';
var PGO_MAX=5;
function pgoClose(){if(PGO.box){PGO.box.remove();PGO.box=null}PGO.items=[];PGO.el=null;PGO.sel=0}
/* the part of a line that names a place: "open the remote access settings" is "remote access" */
function pgoQuery(v){
  v=String(v||'').trim();
  if(v.length<2||v.length>80||/\n/.test(v)||/^[@/]/.test(v))return '';
  let q=v.toLowerCase().replace(/[?!.]+$/,'').trim();
  q=q.replace(/^(please\s+)?(can you\s+|could you\s+)?(open( up)?|show( me)?|go to|take me to|bring up|where( is|'s| are| do i)?|find|turn (on|off)|switch (on|off)|change|set up|setup)\s+/,'');
  q=q.replace(/^(the|my)\s+/,'').replace(/\s+(settings?|page|tab|screen|pane|please)$/,'').trim();
  if(q.length<2||q.split(/\s+/).length>5)return '';
  return q;
}
function pgoFind(q,max,floor){
  if(typeof placesAll!=='function'||typeof placeScore!=='function')return [];
  const ok=typeof zeroPlaceOk==='function'?zeroPlaceOk:()=>true;
  return placesAll().filter(p=>APPS[p.app]&&ok(p)).map(p=>({p,s:placeScore(q,p)}))
    .filter(x=>x.s>=(floor||2.2)).sort((a,b)=>b.s-a.s||(a.p.auto?1:0)-(b.p.auto?1:0))
    .filter((x,i,a)=>a.findIndex(y=>y.p.label===x.p.label)===i).slice(0,max||PGO_MAX).map(x=>x.p);
}
function pgoInput(el){
  clearTimeout(PGO.t);
  PGO.t=setTimeout(()=>{
    if(typeof ATS!=='undefined'&&ATS.box){pgoClose();return}       // an @ address is being picked
    const q=pgoQuery(el.value);
    const items=q?pgoFind(q):[];
    if(!items.length){pgoClose();return}
    const same=PGO.el===el&&PGO.items.length&&PGO.items.every((p,i)=>items[i]===p);
    PGO.el=el;PGO.items=items;if(!same)PGO.sel=0;pgoPaint();
  },140);
}
function pgoChoose(i){
  const el=PGO.el,p=PGO.items[i-1];
  if(!p){pgoClose();return}
  const short=el&&el.value.trim().split(/\s+/).length<=6;
  pgoClose();
  if(short&&el){el.value='';el.dispatchEvent(new Event('input',{bubbles:true}))}
  p.go();
}
function pgoRow(cls,i){const r=document.createElement('div');r.className='ats-row '+cls;r.dataset.i=i;r.setAttribute('role','option');
  r.id='pgo-'+i;r.setAttribute('aria-selected',String(PGO.sel===i));if(PGO.sel===i)r.classList.add('on');return r}
function pgoPaint(){
  const el=PGO.el;if(!el||!PGO.items.length){pgoClose();return}
  if(!PGO.box){PGO.box=document.createElement('div');PGO.box.className='ats pgo';PGO.box.setAttribute('role','listbox');
    PGO.box.setAttribute('aria-label','Send, or go to');document.body.appendChild(PGO.box);
    PGO.box.addEventListener('pointerdown',e=>{const r=e.target.closest('[data-i]');if(!r)return;
      e.preventDefault();const i=+r.dataset.i;if(i===0){const f=PGO.el;pgoClose();if(f)f.focus();return}pgoChoose(i)})}
  PGO.box.textContent='';
  // your own line first: Enter sends it, as it always did
  const me=pgoRow('pgo-me',0);
  const mi=document.createElement('span');mi.className='ats-dot pgo-ic pgo-send';mi.textContent='↵';
  const mn=document.createElement('span');mn.className='ats-name pgo-text';mn.textContent=el.value.trim();
  const ms=document.createElement('span');ms.className='ats-sub';ms.textContent='Send';
  me.append(mi,mn,ms);PGO.box.appendChild(me);
  const head=document.createElement('div');head.className='pgo-head';head.textContent='Go to';PGO.box.appendChild(head);
  PGO.items.forEach((p,i)=>{
    const r=pgoRow('',i+1);
    const ic=document.createElement('span');ic.className='ats-dot pgo-ic';
    if(typeof appIcon==='function')ic.innerHTML=appIcon(p.app,22);     // our own drawing, never typed text
    if(p.logo&&KLOGO[p.logo]!=='none'){const g=new Image();g.alt='';g.onload=()=>{KLOGO[p.logo]='here';ic.replaceChildren(g)};g.onerror=()=>{KLOGO[p.logo]='none'};g.src='/api/connectors/logo/'+encodeURIComponent(p.logo)}
    const n=document.createElement('span');n.className='ats-name';n.textContent=p.label;
    const s=document.createElement('span');s.className='ats-sub';s.textContent=p.hint;
    r.append(ic,n,s);PGO.box.appendChild(r);
  });
  el.setAttribute('aria-activedescendant','pgo-'+PGO.sel);
  const b=el.getBoundingClientRect(),w=Math.min(440,innerWidth-32);
  PGO.box.style.width=w+'px';
  PGO.box.style.left=Math.max(16,Math.min(b.left,innerWidth-w-16))+'px';
  const h=PGO.box.offsetHeight;
  PGO.box.style.top=Math.max(8,b.top-h-6)+'px';
}
function pgoMove(d){
  PGO.sel=Math.max(0,Math.min(PGO.items.length,PGO.sel+d));
  if(!PGO.box)return;
  PGO.box.querySelectorAll('[data-i]').forEach(r=>{const on=+r.dataset.i===PGO.sel;r.classList.toggle('on',on);r.setAttribute('aria-selected',String(on));
    if(on)r.scrollIntoView({block:'nearest'})});
  if(PGO.el)PGO.el.setAttribute('aria-activedescendant','pgo-'+PGO.sel);
}
document.addEventListener('input',e=>{const el=e.target;if(el&&el.matches&&el.matches(PGO_FIELDS))pgoInput(el)},true);
/* capture, so a pick is taken before the field's own Enter sends the line */
document.addEventListener('keydown',e=>{
  if(!PGO.box||e.target!==PGO.el)return;
  if(e.key==='Escape'){pgoClose();return}
  if(e.key==='ArrowDown'){e.preventDefault();pgoMove(1);return}
  if(e.key==='ArrowUp'&&PGO.sel>0){e.preventDefault();pgoMove(-1);return}
  if(e.key==='Tab'&&!e.shiftKey){e.preventDefault();e.stopImmediatePropagation();pgoChoose(PGO.sel||1);return}
  if(e.key==='Enter'&&!e.shiftKey){
    if(PGO.sel>0){e.preventDefault();e.stopImmediatePropagation();pgoChoose(PGO.sel);return}
    pgoClose();                                                 // your line: sent by the field as before
  }
},true);
document.addEventListener('focusout',e=>{if(e.target===PGO.el)setTimeout(()=>{if(document.activeElement!==PGO.el)pgoClose()},140)},true);
addEventListener('resize',()=>{if(PGO.box)pgoPaint()});

/* The agent's open_place (tools.open_place → shellCmd): find the place in the same index and
   open it here. What this account may not use is never opened, and is said as that. */
async function placeOpen(words){
  const said=String(words||'').trim();
  const q=pgoQuery(said)||said.toLowerCase();
  if(!q)throw 'say what to open';
  if(typeof PLACEIDX!=='undefined'&&!PLACEIDX.rows.length){
    if(typeof placesIndexSoon==='function')placesIndexSoon();
    if(PLACEIDX.busy)try{await PLACEIDX.busy}catch(e){}
  }
  const hit=pgoFind(q,1,2)[0];
  if(hit){hit.go();return `opened ${hit.label} (${hit.hint}) on the person's screen`}
  if(typeof placeAdmin==='function'&&!placeAdmin()&&typeof placeScore==='function'){
    const adm=PLACES.concat(typeof PLACEIDX!=='undefined'?PLACEIDX.rows:[]).filter(p=>p.adm)
      .map(p=>({p,s:placeScore(q,p)})).filter(x=>x.s>=2).sort((a,b)=>b.s-a.s)[0];
    if(adm)throw `${adm.p.label} is a setting only an admin of this machine can use, so it was not opened`;
  }
  const near=pgoFind(q,3,1).map(p=>p.label);
  throw `nothing in Bento matches "${said}"`+(near.length?`. Closest: ${near.join(', ')}`:'');
}
