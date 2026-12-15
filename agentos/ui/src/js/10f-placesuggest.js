/* ---------------- a place named in a chat: offered as a door while you type ----------------
   Asked for as "in Bento's chat and search all the keywords should be indexed: sometimes I
   would want to say remote, or jail". The prompt bar already lists places (05b-places.js);
   Chat's composer and every app's agent panel did not, so "remote" typed there went to the
   agent, which can't open a pane for you.

   While what is typed is short and names a place (a word of it, whole or its start), up to
   three doors are offered above the field: the place, and where it lives. A tap opens it.
   Nothing is sent and the text stays: Enter still sends the message, and somebody asking the
   agent about remote access gets an answer as well as the door. The list is placesAll(), so
   what this account may not use is not offered. The prompt bar has its own list and is left out.

   Faces: GUI and SUI. TUI: `bento help --all` is the terminal's index of the same places. */
var PGO={box:null,el:null,items:[],t:0};
var PGO_FIELDS='#input,.cp-in';
function pgoClose(){if(PGO.box){PGO.box.remove();PGO.box=null}PGO.items=[];PGO.el=null}
function pgoWanted(v){
  v=String(v||'').trim();
  if(v.length<3||v.length>40||/[?\n]/.test(v)||/^[@/]/.test(v))return '';
  return v.split(/\s+/).length<=4?v:'';
}
function pgoFind(q){
  if(typeof placesAll!=='function'||typeof placeScore!=='function')return [];
  const ok=typeof zeroPlaceOk==='function'?zeroPlaceOk:()=>true;
  return placesAll().filter(p=>APPS[p.app]&&ok(p)).map(p=>({p,s:placeScore(q,p)}))
    .filter(x=>x.s>=2.2).sort((a,b)=>b.s-a.s||(a.p.auto?1:0)-(b.p.auto?1:0))
    .filter((x,i,a)=>a.findIndex(y=>y.p.label===x.p.label)===i).slice(0,3).map(x=>x.p);
}
function pgoInput(el){
  clearTimeout(PGO.t);
  PGO.t=setTimeout(()=>{
    if(typeof ATS!=='undefined'&&ATS.box){pgoClose();return}       // an @ address is being picked
    const q=pgoWanted(el.value);
    const items=q?pgoFind(q):[];
    if(!items.length){pgoClose();return}
    PGO.el=el;PGO.items=items;pgoPaint();
  },160);
}
function pgoPaint(){
  const el=PGO.el;if(!el||!PGO.items.length){pgoClose();return}
  if(!PGO.box){PGO.box=document.createElement('div');PGO.box.className='ats pgo';PGO.box.setAttribute('role','listbox');
    PGO.box.setAttribute('aria-label','Go to');document.body.appendChild(PGO.box);
    PGO.box.addEventListener('pointerdown',e=>{const r=e.target.closest('[data-i]');if(!r)return;
      e.preventDefault();const p=PGO.items[+r.dataset.i];pgoClose();if(p)p.go()})}
  PGO.box.textContent='';
  const head=document.createElement('div');head.className='pgo-head';head.textContent='Go to';PGO.box.appendChild(head);
  PGO.items.forEach((p,i)=>{
    const r=document.createElement('div');r.className='ats-row';r.dataset.i=i;r.setAttribute('role','option');
    const ic=document.createElement('span');ic.className='ats-dot pgo-ic';
    if(typeof appIcon==='function')ic.innerHTML=appIcon(p.app,22);     // our own drawing, never typed text
    const n=document.createElement('span');n.className='ats-name';n.textContent=p.label;
    const s=document.createElement('span');s.className='ats-sub';s.textContent=p.hint;
    r.append(ic,n,s);PGO.box.appendChild(r);
  });
  const b=el.getBoundingClientRect(),w=Math.min(420,innerWidth-32);
  PGO.box.style.width=w+'px';
  PGO.box.style.left=Math.max(16,Math.min(b.left,innerWidth-w-16))+'px';
  const h=PGO.box.offsetHeight;
  PGO.box.style.top=Math.max(8,b.top-h-6)+'px';
}
document.addEventListener('input',e=>{const el=e.target;if(el&&el.matches&&el.matches(PGO_FIELDS))pgoInput(el)},true);
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&PGO.box)pgoClose();
  if(e.key==='Enter'&&PGO.box&&e.target===PGO.el)pgoClose()},true);
document.addEventListener('focusout',e=>{if(e.target===PGO.el)setTimeout(()=>{if(document.activeElement!==PGO.el)pgoClose()},140)},true);
addEventListener('resize',()=>{if(PGO.box)pgoPaint()});
