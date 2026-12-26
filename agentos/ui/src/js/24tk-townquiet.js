/* A quiet town: its name cards can be put away, and on a small screen its buttons fold into one.
   Asked for with a phone picture: "very cluttered with labels … hide out options … keep basic
   animation for the town". On a small screen the cards start hidden and the controls start folded; on a
   wide one everything is shown until the person hides it. A choice is this browser's (`town.labels`).
   What never hides is a department waiting for the person's answer. Tapping a building still opens it.
   GUI and SUI only: `bento office` in a terminal has no picture to clear. */
var TQ={open:false,sig:''};
var TQ_SMALL=640;
function tqSmall(){return OF3.cw>0&&OF3.cw<=TQ_SMALL}
function tqLabels(){let o=null;try{o=localStorage.getItem('town.labels')}catch(e){}return o===null?!tqSmall():o==='1'}
function tqSetLabels(on){try{localStorage.setItem('town.labels',on?'1':'0')}catch(e){}TQ.sig='';tqSync();if(typeof officeKick==='function')officeKick()}
function tqOpen(on){TQ.open=on;TQ.sig='';tqSync()}
/* Called with every overlay: writes to the page only when something changed. */
function tqSync(){
  const ui=OF3.ui;if(!ui)return;
  const t=ui.querySelector('.isl-time'),on=!!(OF3.island&&t),small=on&&tqSmall(),lab=!on||tqLabels();
  const sig=[on,small,lab,TQ.open,!!(t&&t.querySelector('.tq-lab')),!!ui.querySelector('.tq-more')].join();
  if(sig===TQ.sig&&TQ.ui===ui)return;
  TQ.ui=ui;
  ui.classList.toggle('quiet',!lab);ui.classList.toggle('small',small);ui.classList.toggle('tq-open',small&&TQ.open);
  if(t&&!t.querySelector('.tq-lab')){
    const b=document.createElement('button');b.className='isl-tb tq-lab';b.type='button';b.title='Show or hide the names over the buildings';
    b.onclick=e=>{e.stopPropagation();tqSetLabels(!tqLabels())};(t.querySelector('.tg-gos')||t).appendChild(b);
  }
  const b=t&&t.querySelector('.tq-lab');if(b){b.textContent=lab?'Hide labels':'Show labels';b.setAttribute('aria-pressed',String(lab))}
  let m=ui.querySelector('.tq-more');
  if(small&&!m){
    m=document.createElement('button');m.className='tq-more';m.type='button';
    m.onclick=e=>{e.stopPropagation();tqOpen(!TQ.open)};ui.appendChild(m);
  }else if(!small&&m){m.remove();m=null}
  if(m){m.textContent=TQ.open?'✕':'⋯';m.setAttribute('aria-expanded',String(TQ.open));m.setAttribute('aria-label',TQ.open?'Close the town options':'Town options: labels, play, edit, towns, tour, time and zoom')}
  TQ.sig=[on,small,lab,TQ.open,!!b,!!m].join();
}
if(typeof document!=='undefined'&&document.addEventListener){
  // a tap anywhere else, or on something that takes over the screen, folds them again
  document.addEventListener('click',e=>{if(!TQ.open)return;const t=e.target;
    if(t&&t.closest&&t.closest('.tq-more,.of3-zoom,.tq-lab,.isl-time')&&!t.closest('.tg-go'))return;tqOpen(false)},true);
  document.addEventListener('keydown',e=>{if(e.key==='Escape'&&TQ.open)tqOpen(false)});
}
/* The closed building under a tap, by the box its walls and roof fill on screen; the nearest one wins.
   With the names away the building is the only door to a room, so its walls count, not just its floor. */
function tqBuildingAt(x,y){
  const b=of3Project(new OF3.T.Vector3(0,.9,0));if(Math.hypot(x-b.x,y-b.y)<20)return '';   // the fountain in the square is the Brain's
  let best='',by=-1e9;
  ((OFFICE.L||{}).rooms||[]).forEach(r=>{
    const s=(ISL.shells||[]).find(q=>q.key===r.kind+':'+r.name);if(!s||s.t>.4)return;
    let x0=1e9,x1=-1e9,y0=1e9,y1=-1e9;
    [[r.x,r.y],[r.x+r.w,r.y],[r.x+r.w,r.y+r.h],[r.x,r.y+r.h]].forEach(q=>[OF3_SLAB,OF3_SLAB+(s.H||1)*1.5].forEach(h=>{
      const p=of3Project(of3W(q[0],q[1],h));x0=Math.min(x0,p.x);x1=Math.max(x1,p.x);y0=Math.min(y0,p.y);y1=Math.max(y1,p.y)}));
    if(x>x0&&x<x1&&y>y0&&y<y1&&y1>by){by=y1;best=r.name}});
  return best;
}
/* A phone draws the light town (worldQuality), which had no snow and six frames a second. One with a
   graphics chip gets the basic movement back: water, falling snow or rain, birds. Never where the drawing
   is software, on a small machine's own screen, or when the person asked for less motion. */
function tqLive(r){
  if(OF3.hq||!document.body.classList.contains('dev-mobile')||(typeof liteScreen==='function'&&liteScreen()))return false;
  try{const gl=r.getContext(),x=gl.getExtension('WEBGL_debug_renderer_info');
    return !(x&&/swiftshader|llvmpipe|software/i.test(gl.getParameter(x.UNMASKED_RENDERER_WEBGL)))}catch(e){return false}
}
